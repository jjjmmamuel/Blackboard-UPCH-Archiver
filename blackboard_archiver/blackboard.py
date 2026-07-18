from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from time import perf_counter
from typing import Any
from urllib.parse import urldefrag, urljoin, urlparse

from playwright.async_api import BrowserContext, Page, TimeoutError as PlaywrightTimeoutError

from .config import AppConfig
from .models import Course, FileCandidate
from .utils import normalize_space, url_has_allowed_extension


COURSE_URL_RE = re.compile(r"/ultra/courses/([^/?#]+)", flags=re.I)
GENERIC_SECTION_LABELS = {
    "expandir",
    "contraer",
    "mostrar",
    "ocultar",
    "más opciones",
    "mas opciones",
    "opciones",
    "menú",
    "menu",
}


class BlackboardNavigator:
    def __init__(
        self,
        context: BrowserContext,
        config: AppConfig,
        diagnostics_dir: Path,
    ) -> None:
        self.context = context
        self.config = config
        self.diagnostics_dir = diagnostics_dir
        self.diagnostics_dir.mkdir(parents=True, exist_ok=True)

    async def ensure_authenticated(self, page: Page) -> None:
        await page.goto(self.config.blackboard_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(1500)

        if await self._looks_like_login(page):
            print("\nBlackboard solicita autenticación.")
            print("1. Inicia sesión en la ventana del navegador.")
            print("2. Completa cualquier verificación que Blackboard solicite.")
            print("3. Cuando aparezca la página principal de Blackboard, vuelve aquí.")
            await asyncio.to_thread(input, "Pulsa ENTER para continuar... ")

        try:
            await page.goto(self.config.courses_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(2500)
        except PlaywrightTimeoutError:
            pass

        if await self._looks_like_login(page):
            raise RuntimeError(
                "La sesión no quedó autenticada. Ejecuta de nuevo e inicia sesión antes de pulsar ENTER."
            )

    async def discover_courses(self, page: Page, year: str) -> list[Course]:
        await page.goto(self.config.courses_url, wait_until="domcontentloaded")
        try:
            await page.wait_for_selector("article[data-course-id]", timeout=min(self.config.timeout_ms, 15_000))
        except PlaywrightTimeoutError:
            pass
        await page.wait_for_timeout(1200)
        await self._scroll_until_stable(page)

        # En la instalación UPCH, los títulos de curso tienen href="javascript:void(0)".
        # El identificador real está en article[data-course-id], por ejemplo _38326_1.
        # Por ello no se puede descubrir cursos buscando únicamente URLs /ultra/courses/.
        raw_cards = await page.evaluate(
            r"""
            () => {
                const clean = value => (value || '').replace(/\s+/g, ' ').trim();
                const termFor = article => {
                    const group = article.closest('.default-group, [class*="term-"]');
                    let node = group?.previousElementSibling || null;
                    while (node) {
                        const heading = node.matches?.('.course-card-term-name')
                            ? node.querySelector('h1,h2,h3,h4')
                            : null;
                        if (heading) return clean(heading.innerText || heading.textContent);
                        node = node.previousElementSibling;
                    }
                    const section = article.closest('section');
                    return clean(section?.querySelector('.course-card-term-name h1, .course-card-term-name h2, .course-card-term-name h3, .course-card-term-name h4')?.innerText);
                };

                return [...document.querySelectorAll('article[data-course-id]')].map(article => {
                    const titleEl = article.querySelector(
                        '.js-course-title-element, [id^="course-name-"], .course-title h4, .course-title'
                    );
                    const codeEl = article.querySelector(
                        '[id^="course-id-"], .multi-column-course-id, .course-id'
                    );
                    const courseId = clean(article.getAttribute('data-course-id'));
                    return {
                        course_id: courseId,
                        title: clean(titleEl?.innerText || titleEl?.textContent),
                        code: clean(codeEl?.innerText || codeEl?.textContent),
                        term: termFor(article),
                        card_text: clean(article.innerText || article.textContent),
                        card_id: article.id || ''
                    };
                });
            }
            """
        )

        (self.diagnostics_dir / "course_cards.json").write_text(
            json.dumps(raw_cards, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        courses: dict[str, Course] = {}
        origin = self._origin(self.config.courses_url)
        for item in raw_cards:
            course_id = normalize_space(item.get("course_id", ""))
            if not course_id:
                continue
            combined = normalize_space(
                f"{item.get('title', '')} {item.get('code', '')} "
                f"{item.get('term', '')} {item.get('card_text', '')}"
            )
            if year.casefold() not in combined.casefold():
                continue
            title = normalize_space(item.get("title", ""))
            if not title:
                title = self._best_course_title("", item.get("card_text", ""), year)
            canonical = f"{origin}/ultra/courses/{course_id}/outline"
            courses[course_id] = Course(title=title, url=canonical, course_id=course_id)

        # Fallback para otras instalaciones de Blackboard que sí exponen URLs reales.
        if not courses:
            raw_links = await page.locator("a[href]").evaluate_all(
                """
                links => links.map(a => ({
                    href: a.href,
                    text: (a.innerText || a.textContent || '').trim(),
                    parent: (a.closest('article, li, section, div')?.innerText || '').trim()
                }))
                """
            )
            for item in raw_links:
                href = item.get("href", "")
                match = COURSE_URL_RE.search(href)
                if not match:
                    continue
                combined = normalize_space(f"{item.get('text', '')} {item.get('parent', '')}")
                if year.casefold() not in combined.casefold():
                    continue
                course_id = match.group(1)
                title = self._best_course_title(item.get("text", ""), item.get("parent", ""), year)
                courses[course_id] = Course(
                    title=title,
                    url=f"{origin}/ultra/courses/{course_id}/outline",
                    course_id=course_id,
                )

        if not courses:
            await self.save_page_diagnostics(page, "courses_not_found")
        return sorted(courses.values(), key=lambda course: course.title.casefold())

    async def prepare_course_page(self, page: Page, course: Course) -> None:
        """Abre el curso y obliga a Ultra a cargar carpetas y módulos una sola vez.

        Blackboard virtualiza parte del contenido. Intentar mantener *todo* abierto a la
        vez es lento y, además, varias secciones vuelven a mostrarse como cerradas al
        desplazarse. Lo importante no es que el chevrón termine abierto, sino que cada
        contenedor haya sido activado al menos una vez para que sus hijos entren al DOM.
        """
        navigation_timeout = min(self.config.timeout_ms, 20_000)
        await page.goto(course.url, wait_until="domcontentloaded", timeout=navigation_timeout)
        await page.wait_for_timeout(1_200)

        started = perf_counter()
        stats = await self._expand_all_sections_recursively(
            page,
            max_clicks=getattr(self.config, "max_expand_controls", 260),
        )
        elapsed = perf_counter() - started
        stats["elapsed_seconds"] = round(elapsed, 2)
        (self.diagnostics_dir / f"course_{course.course_id}_expansion_stats.json").write_text(
            json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            "  Contenido cargado: "
            f"{stats['processed']} secciones en {elapsed:.1f} s "
            f"({stats['failed']} sin confirmar)"
        )
        await page.evaluate("window.scrollTo(0, 0)")

    async def discover_file_candidates(self, page: Page, course: Course) -> list[FileCandidate]:
        await self.prepare_course_page(page, course)

        candidates: dict[str, FileCandidate] = {}
        root_links = await self._extract_links(page)
        await self._write_outline_inventory(course, root_links, "root")

        document_pages: list[tuple[str, tuple[str, ...], str]] = []
        root_direct_urls: set[str] = set()
        current_url = self._normalize_visit_url(page.url)
        for item in root_links:
            url = item["href"]
            label = item["text"] or "archivo"
            section_path = tuple(item.get("sections", []))
            if self._is_direct_file_url(url):
                root_direct_urls.add(url)
                self._add_candidate(
                    candidates,
                    FileCandidate(course.title, page.url, label, url, section_path),
                )
            elif (
                self._is_course_document_url(url, course.course_id)
                and self._normalize_visit_url(url) != current_url
            ):
                document_pages.append((url, section_path, label))

        # El DOM puede repetir el mismo documento en distintos lugares. Se conserva la
        # ruta más profunda, que suele ser la ubicación académica real.
        deduped_documents: dict[str, tuple[str, tuple[str, ...], str]] = {}
        for url, section_path, label in document_pages:
            key = self._normalize_visit_url(url)
            existing = deduped_documents.get(key)
            if existing is None or len(section_path) > len(existing[1]):
                deduped_documents[key] = (url, section_path, label)
        document_pages = list(deduped_documents.values())

        document_limit = max(1, self.config.max_document_pages_per_course)
        if len(document_pages) > document_limit:
            print(
                f"  [AVISO] Se alcanzó el límite de {document_limit} documentos internos "
                f"en {course.title}."
            )
            document_pages = document_pages[:document_limit]

        if document_pages:
            print(f"  Documentos con contenido interno: {len(document_pages)}")

        # La v0.5 creaba una pestaña, expandía de nuevo todo el curso y esperaba varios
        # segundos por *cada* documento. Eso explicaba la aparente congelación. La v0.6
        # reutiliza una sola pestaña y lee únicamente los archivos visibles del documento
        # activo. No vuelve a inspeccionar Mensajes, Lista ni el resto del curso.
        detail: Page | None = None
        inspected_documents = 0
        ambiguous_documents: list[dict[str, Any]] = []
        document_started = perf_counter()
        try:
            if document_pages:
                detail = await self.context.new_page()
            for index, (url, inherited_path, parent_label) in enumerate(document_pages, start=1):
                assert detail is not None
                inspected_documents += 1
                print(
                    f"    [{index}/{len(document_pages)}] "
                    f"{normalize_space(parent_label)[:90] or 'Documento sin título'}"
                )
                try:
                    navigation_timeout = min(
                        self.config.timeout_ms,
                        getattr(self.config, "document_navigation_timeout_ms", 12_000),
                    )
                    await detail.goto(url, wait_until="domcontentloaded", timeout=navigation_timeout)
                    await detail.wait_for_timeout(
                        getattr(self.config, "document_render_wait_ms", 700)
                    )
                    detail_links = await self._extract_links(detail, visible_only=True)

                    document_path = self._document_section_path(inherited_path, parent_label)
                    direct_found = 0
                    for item in detail_links:
                        child_url = item["href"]
                        if (
                            not self._is_direct_file_url(child_url)
                            or child_url in root_direct_urls
                        ):
                            continue
                        direct_found += 1
                        label = item["text"] or parent_label or "archivo"
                        self._add_candidate(
                            candidates,
                            FileCandidate(
                                course.title,
                                detail.url,
                                label,
                                child_url,
                                document_path,
                            ),
                        )

                    # Algunos visores no marcan sus adjuntos como visibles. Solo se
                    # acepta un enlace oculto cuando es el único posible; si aparecen
                    # varios, se registran como ambiguos en vez de mezclarlos con otra
                    # unidad, que fue precisamente el fallo observado en la v0.5.
                    if direct_found == 0:
                        all_links = await self._extract_links(detail)
                        hidden_direct = [
                            item
                            for item in all_links
                            if self._is_direct_file_url(item["href"])
                            and item["href"] not in root_direct_urls
                        ]
                        if len(hidden_direct) == 1:
                            item = hidden_direct[0]
                            child_url = item["href"]
                            label = item["text"] or parent_label or "archivo"
                            self._add_candidate(
                                candidates,
                                FileCandidate(
                                    course.title,
                                    detail.url,
                                    label,
                                    child_url,
                                    document_path,
                                ),
                            )
                        elif hidden_direct:
                            ambiguous_documents.append(
                                {
                                    "document_url": url,
                                    "document_label": parent_label,
                                    "section_path": list(document_path),
                                    "possible_files": hidden_direct,
                                }
                            )
                except Exception as exc:
                    await self._record_navigation_error(course, url, exc)
        finally:
            if detail is not None and not detail.is_closed():
                await detail.close()

        if inspected_documents:
            print(
                f"  Documentos inspeccionados en "
                f"{perf_counter() - document_started:.1f} s"
            )

        if ambiguous_documents:
            (self.diagnostics_dir / f"course_{course.course_id}_ambiguous_document_files.json").write_text(
                json.dumps(ambiguous_documents, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(
                f"  [AVISO] {len(ambiguous_documents)} documentos tuvieron enlaces "
                "ocultos ambiguos; se registraron sin mezclarlos."
            )

        inventory = [
            {
                "label": candidate.label,
                "url": candidate.url,
                "source_page": candidate.source_page,
                "section_path": list(candidate.section_path),
            }
            for candidate in sorted(
                candidates.values(), key=lambda item: (item.section_path, item.label.casefold())
            )
        ]
        (self.diagnostics_dir / f"course_{course.course_id}_files.json").write_text(
            json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        if not candidates:
            await self.save_page_diagnostics(page, f"course_{course.course_id}_no_files")
        return list(candidates.values())

    async def save_page_diagnostics(self, page: Page, stem: str) -> None:
        safe_stem = re.sub(r"[^a-zA-Z0-9_.-]+", "_", stem)
        try:
            await page.screenshot(path=self.diagnostics_dir / f"{safe_stem}.png", full_page=True)
        except Exception:
            pass
        try:
            (self.diagnostics_dir / f"{safe_stem}.html").write_text(
                await page.content(), encoding="utf-8"
            )
        except Exception:
            pass
        try:
            snapshot = await self._extract_links(page)
            (self.diagnostics_dir / f"{safe_stem}_links.json").write_text(
                json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass
        try:
            controls = await self._extract_expandable_controls(page)
            (self.diagnostics_dir / f"{safe_stem}_expandables.json").write_text(
                json.dumps(controls, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

    async def _looks_like_login(self, page: Page) -> bool:
        selectors = [
            'input[type="password"]',
            'input[name*="password" i]',
            'input[autocomplete="current-password"]',
        ]
        for selector in selectors:
            if await page.locator(selector).count():
                return True
        text = normalize_space(await page.locator("body").inner_text())
        return "Nombre de usuario" in text and "Contraseña" in text

    async def _scroll_until_stable(self, page: Page, max_rounds: int | None = None) -> None:
        previous_height = -1
        stable_rounds = 0
        rounds = max_rounds if max_rounds is not None else min(self.config.max_scroll_rounds, 18)
        for _ in range(max(1, rounds)):
            height = await page.evaluate("document.documentElement.scrollHeight")
            await page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
            await page.wait_for_timeout(280)
            if height == previous_height:
                stable_rounds += 1
                if stable_rounds >= 2:
                    break
            else:
                stable_rounds = 0
            previous_height = height
        await page.evaluate("window.scrollTo(0, 0)")

    async def _expand_all_sections_recursively(
        self, page: Page, *, max_clicks: int = 260
    ) -> dict[str, int]:
        """Activa cada carpeta/módulo una sola vez con eventos reales de Playwright.

        El diagnóstico de la v0.5 mostró que casi todos los controles seguían en
        ``aria-expanded=false``. La causa era sutil: se usaba ``element.click()`` dentro
        de JavaScript y el DOM de React desaparecía por un instante; el código tomaba
        esa desaparición como éxito aunque el nuevo control reapareciera cerrado.

        Aquí se usa un clic real de Playwright, se comprueba que el contenedor haya
        cargado y se evita volver a pulsar el mismo control. Esto también impide que una
        segunda pasada cierre accidentalmente contenido ya cargado.
        """
        processed: set[str] = set()
        failed: set[str] = set()
        loaded = 0
        idle_rounds = 0
        max_clicks = max(1, max_clicks)

        while len(processed) < max_clicks:
            controls = await page.evaluate(
                r"""
                processed => {
                    const scope = document.querySelector('main, [role="main"], #main-content') || document.body;
                    return [...scope.querySelectorAll('[aria-controls]')]
                        .map(el => {
                            const target = el.getAttribute('aria-controls') || '';
                            if (!/^(folder|learning-module)-contents-/.test(target)) return null;
                            if (processed.includes(target)) return null;
                            if (el.closest('nav, header, aside, [role="navigation"], [role="tablist"], [role="menu"], [role="dialog"]')) return null;
                            const rect = el.getBoundingClientRect();
                            const text = (el.innerText || el.getAttribute('aria-label') || el.title || '')
                                .replace(/\s+/g, ' ').trim();
                            return {
                                target,
                                text,
                                expanded: el.getAttribute('aria-expanded'),
                                visible: rect.width > 0 && rect.height > 0
                            };
                        })
                        .filter(Boolean);
                }
                """,
                sorted(processed),
            )

            if not controls:
                if idle_rounds >= 2:
                    break
                # Una pasada rápida de desplazamiento obliga a Ultra a montar controles
                # perezosos, pero no espera a que toda la página quede estable.
                await page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
                await page.wait_for_timeout(220)
                await page.evaluate("window.scrollTo(0, 0)")
                await page.wait_for_timeout(180)
                idle_rounds += 1
                continue

            idle_rounds = 0
            item = controls[0]
            target = str(item.get("target", ""))
            if not target:
                continue
            processed.add(target)

            locator = page.locator(f'[aria-controls="{target}"]').first
            success = await self._activate_content_control(page, locator, target)
            if success:
                loaded += 1
            else:
                failed.add(target)

            if len(processed) % 10 == 0:
                print(f"    Secciones procesadas: {len(processed)}", end="\r")

            # Tras abrir un padre pueden aparecer hijos nuevos. Una pausa muy corta es
            # suficiente; no se usa el antiguo timeout de cinco segundos por control.
            await page.wait_for_timeout(90)

        if processed:
            print(" " * 60, end="\r")
        return {
            "processed": len(processed),
            "loaded": loaded,
            "failed": len(failed),
            "max_clicks": max_clicks,
        }

    async def _activate_content_control(
        self, page: Page, locator, target: str
    ) -> bool:
        """Intenta abrir/cargar un control con tres mecanismos de bajo costo."""
        try:
            await locator.scroll_into_view_if_needed(timeout=1_200)
        except Exception:
            pass

        if await self._content_control_loaded(page, target):
            return True

        attempts = ("click", "enter", "container")
        for attempt in attempts:
            try:
                current = page.locator(f'[aria-controls="{target}"]').first
                if attempt == "click":
                    await current.click(timeout=1_800, force=True)
                elif attempt == "enter":
                    await current.focus(timeout=900)
                    await current.press("Enter", timeout=900)
                else:
                    owner = current.locator(
                        "xpath=ancestor::div[contains(@class,'click-to-invoke-container')][1]"
                    )
                    if await owner.count():
                        await owner.click(timeout=1_500, force=True)
                    else:
                        continue
            except Exception:
                continue

            await page.wait_for_timeout(260)
            if await self._content_control_loaded(page, target):
                return True
        return False

    async def _content_control_loaded(self, page: Page, target: str) -> bool:
        try:
            return bool(
                await page.evaluate(
                    r"""
                    target => {
                        const toggle = document.querySelector(`[aria-controls="${CSS.escape(target)}"]`);
                        if (toggle?.getAttribute('aria-expanded') === 'true') return true;
                        const content = document.getElementById(target);
                        if (!content) return false;
                        // Una sección puede volver a verse cerrada tras el scroll, pero si
                        // sus hijos ya fueron montados el objetivo de descubrimiento está
                        // cumplido.
                        return Boolean(
                            content.querySelector(
                                '[data-content-id], [aria-controls], a[href], [data-ally-file-preview-url]'
                            ) || (content.textContent || '').trim()
                        );
                    }
                    """,
                    target,
                )
            )
        except Exception:
            return False

    async def _count_content_collapsed_controls(
        self, page: Page, blocked_controls: set[str] | None = None
    ) -> int:
        blocked = sorted(blocked_controls or set())
        try:
            return int(
                await page.evaluate(
                    r"""
                    blocked => {
                        const scope = document.querySelector('main, [role="main"], #main-content') || document.body;
                        return [...scope.querySelectorAll('[aria-expanded="false"][aria-controls]')]
                            .filter(el => {
                                const target = el.getAttribute('aria-controls') || '';
                                return /^(folder|learning-module)-contents-/.test(target) &&
                                    !blocked.includes(target) &&
                                    !el.closest('nav, header, aside, [role="navigation"], [role="tablist"], [role="menu"], [role="dialog"]');
                            }).length;
                    }
                    """,
                    blocked,
                )
            )
        except Exception:
            return 0

    async def _click_safe_collapsed_controls_in_viewport(self, page: Page) -> int:
        selector = (
            'main button[aria-expanded="false"], '
            'main [role="button"][aria-expanded="false"], '
            '[role="main"] button[aria-expanded="false"], '
            '[role="main"] [role="button"][aria-expanded="false"], '
            '#main-content button[aria-expanded="false"], '
            '#main-content [role="button"][aria-expanded="false"]'
        )
        locators = page.locator(selector)
        count = min(await locators.count(), 400)
        clicked = 0

        # Se itera de abajo hacia arriba para reducir el desplazamiento causado por cada expansión.
        for index in range(count - 1, -1, -1):
            element = locators.nth(index)
            try:
                safe = await element.evaluate(
                    """
                    el => {
                        if (el.getAttribute('aria-expanded') !== 'false') return false;
                        if (el.closest('nav, header, aside, [role="navigation"], [role="tablist"], [role="menu"], [role="dialog"]')) return false;
                        const rect = el.getBoundingClientRect();
                        if (rect.width <= 0 || rect.height <= 0) return false;
                        if (rect.bottom < 0 || rect.top > window.innerHeight) return false;
                        const text = (
                            el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || ''
                        ).replace(/\\s+/g, ' ').trim().toLowerCase();
                        const bad = [
                            'filtros', 'períodos', 'periodos', 'elementos por página',
                            'perfil', 'cuenta', 'más opciones', 'mas opciones', 'menú principal'
                        ];
                        return !bad.some(value => text === value || text.startsWith(value + ' '));
                    }
                    """
                )
                if not safe:
                    continue
                await element.scroll_into_view_if_needed(timeout=1000)
                try:
                    await element.click(timeout=1600)
                except Exception:
                    await element.evaluate("el => el.click()")
                clicked += 1
                await page.wait_for_timeout(150)
            except Exception:
                continue
        return clicked

    async def _count_safe_collapsed_controls(self, page: Page) -> int:
        try:
            return int(
                await page.evaluate(
                    """
                    () => {
                        const scope = document.querySelector('main, [role="main"], #main-content');
                        if (!scope) return 0;
                        return [...scope.querySelectorAll('[aria-expanded="false"]')].filter(el => {
                            if (el.closest('nav, header, aside, [role="navigation"], [role="tablist"], [role="menu"], [role="dialog"]')) return false;
                            const text = (
                                el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || ''
                            ).replace(/\\s+/g, ' ').trim().toLowerCase();
                            const bad = ['filtros', 'períodos', 'periodos', 'elementos por página', 'perfil', 'cuenta', 'más opciones', 'mas opciones'];
                            return !bad.some(value => text === value || text.startsWith(value + ' '));
                        }).length;
                    }
                    """
                )
            )
        except Exception:
            return 0

    async def _extract_links(
        self, page: Page, *, visible_only: bool = False
    ) -> list[dict[str, Any]]:
        raw_links = await page.evaluate(
            r"""
            () => {
                const clean = value => (value || '').replace(/\s+/g, ' ').trim();
                const scope = document.querySelector('main, [role="main"], #main-content') || document.body;
                const isRendered = el => {
                    if (!el) return false;
                    const style = getComputedStyle(el);
                    if (style.display === 'none' || style.visibility === 'hidden') return false;
                    const rect = el.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                };
                const controlled = [...scope.querySelectorAll('[aria-expanded][aria-controls]')]
                    .map(toggle => {
                        const id = toggle.getAttribute('aria-controls');
                        const target = id ? document.getElementById(id) : null;
                        if (!target || !/^(folder|learning-module)-contents-/.test(id || '')) return null;
                        const text = clean(toggle.innerText || toggle.getAttribute('aria-label') || toggle.title);
                        let depth = 0;
                        for (let node = target; node && node !== scope; node = node.parentElement) depth += 1;
                        return {toggle, target, text, depth};
                    })
                    .filter(Boolean);

                const exactDescendant = (owner, selector) => {
                    if (!owner) return null;
                    return [...owner.querySelectorAll(selector)]
                        .find(node => node.closest('[data-content-id]') === owner) || null;
                };

                const sectionsFor = el => controlled
                    .filter(item => item.target.contains(el))
                    .sort((a, b) => a.depth - b.depth)
                    .map(item => item.text)
                    .filter(Boolean);

                const ordinary = [...scope.querySelectorAll(
                    'a[href], [role="link"][data-href], [role="link"][data-url], [data-href][role="link"]'
                )];
                const results = ordinary.map(el => {
                    const owner = el.closest('[data-content-id]');
                    const ownPreview = exactDescendant(owner, '[data-ally-file-preview-url]');
                    const rawHref = el.href || el.getAttribute('data-href') || el.getAttribute('data-url') || '';
                    const isOutlineFile = /\/outline\/file\//i.test(rawHref);
                    const href = isOutlineFile && ownPreview
                        ? ownPreview.getAttribute('data-ally-file-preview-url')
                        : rawHref;
                    const ownTitle = exactDescendant(
                        owner,
                        'a[data-analytics-id*="courseContent.link"], a[class*="contentItemTitle"], button[class*="contentItemTitle"]'
                    );
                    const row = el.closest('li, article, [role="listitem"], section');
                    const rowText = clean(row?.innerText || '');
                    const text = clean(
                        ownTitle?.innerText || el.innerText || el.getAttribute('aria-label') || el.title || rowText.split('\n')[0]
                    );
                    return {
                        href,
                        text,
                        sections: sectionsFor(el),
                        source_href: rawHref,
                        visible: isRendered(owner || el)
                    };
                });

                // Hay adjuntos cuya URL binaria solo existe en un <a> oculto con
                // data-ally-file-preview-url. Se agregan también de forma explícita por
                // si el enlace visible cambia en futuras versiones de Ultra.
                for (const preview of scope.querySelectorAll('[data-ally-file-preview-url]')) {
                    const contentOwner = preview.closest('[data-content-id]');
                    const owner = contentOwner || preview.closest(
                        'li, article, [role="listitem"], section, [role="dialog"]'
                    );
                    const ownTitle = contentOwner
                        ? exactDescendant(
                            contentOwner,
                            'a[data-analytics-id*="courseContent.link"], a[class*="contentItemTitle"], button[class*="contentItemTitle"]'
                        )
                        : owner?.querySelector('a, button, h1, h2, h3, h4');
                    const href = preview.getAttribute('data-ally-file-preview-url') || '';
                    const text = clean(
                        ownTitle?.innerText || ownTitle?.getAttribute('aria-label') ||
                        preview.getAttribute('aria-label') || preview.getAttribute('title') ||
                        owner?.innerText || 'archivo'
                    );
                    results.push({
                        href,
                        text,
                        sections: sectionsFor(preview),
                        source_href: '',
                        visible: isRendered(owner || preview)
                    });
                }
                return results;
            }
            """
        )

        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in raw_links:
            if visible_only and not bool(item.get("visible")):
                continue
            href = urljoin(page.url, item.get("href", ""))
            href = urldefrag(href).url
            if not href or href in seen:
                continue
            if urlparse(href).scheme not in {"http", "https"}:
                continue
            seen.add(href)
            sections = self._clean_section_path(item.get("sections", []), item.get("text", ""))
            result.append(
                {
                    "href": href,
                    "text": normalize_space(item.get("text", "")),
                    "sections": list(sections),
                    "source_href": normalize_space(item.get("source_href", "")),
                    "visible": bool(item.get("visible")),
                }
            )
        return result

    async def _extract_expandable_controls(self, page: Page) -> list[dict[str, Any]]:
        return await page.evaluate(
            """
            () => [...document.querySelectorAll('[aria-expanded]')].map(el => ({
                text: (el.innerText || el.getAttribute('aria-label') || el.title || '').replace(/\\s+/g, ' ').trim(),
                expanded: el.getAttribute('aria-expanded'),
                controls: el.getAttribute('aria-controls'),
                tag: el.tagName,
                role: el.getAttribute('role'),
                in_main: Boolean(el.closest('main, [role="main"], #main-content')),
                in_navigation: Boolean(el.closest('nav, header, aside, [role="navigation"], [role="tablist"]'))
            }))
            """
        )

    async def _write_outline_inventory(
        self, course: Course, links: list[dict[str, Any]], suffix: str
    ) -> None:
        path = self.diagnostics_dir / f"course_{course.course_id}_{suffix}_links.json"
        path.write_text(json.dumps(links, ensure_ascii=False, indent=2), encoding="utf-8")

    async def _record_navigation_error(self, course: Course, url: str, exc: Exception) -> None:
        path = self.diagnostics_dir / f"course_{course.course_id}_navigation_errors.txt"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"{url}\t{type(exc).__name__}: {exc}\n")

    def _is_direct_file_url(self, url: str) -> bool:
        lowered = url.lower()
        return (
            url_has_allowed_extension(url, self.config.allowed_extensions)
            or "/bbcswebdav/" in lowered
            or "/download" in lowered
            or "/generarpdf/" in lowered
            or "download=" in lowered
            or "/file/" in lowered and "/ultra/courses/" in lowered
            or "content-disposition=" in lowered
            or "attachment=" in lowered
        )

    @staticmethod
    def _is_course_document_url(url: str, course_id: str) -> bool:
        """Devuelve True únicamente para páginas de contenido internas reales.

        En UPCH casi todos los enlaces laterales contienen ``/outline``: mensajes,
        asistencia, lista, herramientas y calificaciones. La v0.4 interpretaba ese
        prefijo como contenido y terminaba navegando al apartado de mensajes.

        Los documentos observados en el HTML real usan exactamente:
        ``/ultra/courses/<id>/outline/edit/document/<content-id>``. Se exige que la
        ruta termine allí; por tanto, una URL como ``.../document/<id>/message`` queda
        excluida aunque contenga las mismas palabras.
        """
        parsed = urlparse(urldefrag(url).url)
        course = re.escape(course_id.lower())
        path = parsed.path.lower().rstrip("/")
        pattern = rf"^/ultra/courses/{course}/outline/edit/document/[^/]+$"
        return re.fullmatch(pattern, path) is not None

    @staticmethod
    def _origin(url: str) -> str:
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")

    @staticmethod
    def _canonical_course_url(href: str, course_id: str) -> str:
        parsed = urlparse(href)
        return f"{parsed.scheme}://{parsed.netloc}/ultra/courses/{course_id}/outline"

    @staticmethod
    def _normalize_visit_url(url: str) -> str:
        parsed = urlparse(urldefrag(url).url)
        path = parsed.path.rstrip("/")
        return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{path}?{parsed.query}".rstrip("?")

    @staticmethod
    def _add_candidate(
        candidates: dict[str, FileCandidate], candidate: FileCandidate
    ) -> None:
        existing = candidates.get(candidate.url)
        if existing is None or len(candidate.section_path) > len(existing.section_path):
            candidates[candidate.url] = candidate

    @staticmethod
    def _merge_section_paths(
        inherited: tuple[str, ...], child: tuple[str, ...]
    ) -> tuple[str, ...]:
        if not inherited:
            return child
        if not child:
            return inherited
        if child[: len(inherited)] == inherited:
            return child
        merged: list[str] = list(inherited)
        for segment in child:
            if not merged or merged[-1].casefold() != segment.casefold():
                merged.append(segment)
        return tuple(merged)

    @staticmethod
    def _document_section_path(
        inherited: tuple[str, ...], document_label: str
    ) -> tuple[str, ...]:
        """Ubica adjuntos bajo la sección y el nombre del documento que los contiene."""
        label = normalize_space(document_label)
        if not label:
            return inherited
        if inherited and inherited[-1].casefold() == label.casefold():
            return inherited
        return tuple((*inherited, label))[:8]

    @staticmethod
    def _clean_section_path(raw_sections: list[str], item_text: str) -> tuple[str, ...]:
        cleaned: list[str] = []
        item_key = normalize_space(item_text).casefold()
        for raw in raw_sections:
            value = normalize_space(raw)
            value = re.sub(
                r"^(expandir|contraer|mostrar|ocultar)\s+", "", value, flags=re.I
            )
            value = re.sub(r"\s+(expandir|contraer)$", "", value, flags=re.I)
            if not value:
                continue
            key = value.casefold()
            if key in GENERIC_SECTION_LABELS or key == item_key:
                continue
            if cleaned and cleaned[-1].casefold() == key:
                continue
            cleaned.append(value[:120])
        return tuple(cleaned[:8])

    @staticmethod
    def _best_course_title(text: str, parent: str, year: str) -> str:
        text = normalize_space(text)
        parent_lines = [normalize_space(line) for line in (parent or "").splitlines()]
        ignored = {
            "abierto",
            "open",
            "cerrado",
            "closed",
            "múltiples profesores",
            "multiples profesores",
        }

        def looks_like_code(value: str) -> bool:
            upper = value.upper()
            return bool(
                re.search(r"\b[A-Z]{1,8}\d{2,}-\d{4,}", upper)
                or "_G_" in upper
                or re.fullmatch(r"[_A-Z0-9-]+", upper) and year in upper
            )

        if text and text.casefold() not in ignored and not looks_like_code(text):
            return text[:220]

        options = [line for line in parent_lines if line and line.casefold() not in ignored]
        human_titles = [
            line
            for line in options
            if not looks_like_code(line)
            and any(char.isalpha() for char in line)
            and not line.casefold().startswith(("ivan ", "jose ", "jhonatan ", "profesor"))
        ]
        return max(human_titles or options or [f"Curso {year}"], key=len)[:220]
