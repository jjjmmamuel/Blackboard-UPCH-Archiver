from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright

from .blackboard import BlackboardNavigator
from .config import AppConfig, detect_google_drive_root
from .downloader import AuthenticatedDownloader
from .manifest import Manifest
from .utils import course_folder_name


class BlackboardArchiverApp:
    def __init__(self) -> None:
        self.root = Path(__file__).resolve().parents[1]
        self.config_path = self.root / "config.json"
        self.config = AppConfig.load(self.config_path)

    def configure_interactively(self) -> None:
        print("\nConfiguración de Blackboard UPCH Archiver")
        year = input(f"Periodo/año [{self.config.academic_year}]: ").strip()
        if year:
            self.config.academic_year = year

        detected = detect_google_drive_root()
        if detected:
            proposed = detected / "UPCH" / "Blackboard" / self.config.academic_year
            print(f"Google Drive detectado: {detected}")
            output = input(f"Carpeta de salida [{proposed}]: ").strip()
            self.config.output_directory = output or str(proposed)
        else:
            proposed = Path.home() / "Downloads" / "UPCH_Blackboard" / self.config.academic_year
            print("No se detectó Google Drive para escritorio.")
            output = input(f"Carpeta de salida [{proposed}]: ").strip()
            self.config.output_directory = output or str(proposed)

        self.config.save(self.config_path)
        print(f"Configuración guardada en {self.config_path}")

    def run(
        self,
        *,
        diagnostic_only: bool,
        year_override: str | None = None,
        output_override: str | None = None,
        course_filter: str | None = None,
    ) -> int:
        if year_override:
            self.config.academic_year = year_override
        if output_override:
            self.config.output_directory = output_override
        return asyncio.run(
            self._run_async(
                diagnostic_only=diagnostic_only,
                course_filter=course_filter,
            )
        )

    async def _run_async(
        self, *, diagnostic_only: bool, course_filter: str | None = None
    ) -> int:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        logs_dir = self.root / "logs"
        diagnostics_dir = self.root / "diagnostics" / timestamp
        data_dir = self.root / "data"
        profile_dir = data_dir / "browser-profile"
        logs_dir.mkdir(parents=True, exist_ok=True)
        diagnostics_dir.mkdir(parents=True, exist_ok=True)
        profile_dir.mkdir(parents=True, exist_ok=True)

        logging.basicConfig(
            filename=logs_dir / f"run_{timestamp}.log",
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            encoding="utf-8",
        )

        output_root = self.config.resolve_output_directory()
        output_root.mkdir(parents=True, exist_ok=True)
        print("\n===============================================")
        print(" Blackboard UPCH Archiver v0.6")
        print("===============================================")
        print(f"Periodo filtrado : {self.config.academic_year}")
        print(f"Carpeta de salida: {output_root}")
        print(f"Diagnósticos     : {diagnostics_dir}")

        manifest = Manifest(data_dir / "manifest.sqlite3")
        downloaded_count = 0
        unresolved_csv = diagnostics_dir / "enlaces_pendientes.csv"

        try:
            async with async_playwright() as playwright:
                context = await playwright.chromium.launch_persistent_context(
                    user_data_dir=profile_dir,
                    headless=self.config.headless,
                    slow_mo=self.config.slow_mo_ms,
                    accept_downloads=True,
                    viewport={"width": 1440, "height": 900},
                    locale="es-PE",
                )
                context.set_default_timeout(self.config.timeout_ms)
                page = context.pages[0] if context.pages else await context.new_page()
                navigator = BlackboardNavigator(context, self.config, diagnostics_dir)

                await navigator.ensure_authenticated(page)
                courses = await navigator.discover_courses(page, self.config.academic_year)
                if course_filter:
                    needle = course_filter.casefold().strip()
                    courses = [
                        course
                        for course in courses
                        if needle in course.title.casefold()
                        or needle in course.course_id.casefold()
                    ]
                self._write_courses_report(diagnostics_dir, courses)

                if not courses:
                    if course_filter:
                        print(
                            "\nNo se encontró un curso del periodo que coincida con: "
                            f"{course_filter}"
                        )
                    else:
                        print("\nNo se detectaron cursos que contengan el texto del periodo configurado.")
                    print("Se guardaron capturas y HTML en diagnostics para ajustar los selectores.")
                    await context.close()
                    return 2

                print(f"\nCursos detectados: {len(courses)}")
                for course in courses:
                    print(f"- {course.title}")

                if diagnostic_only:
                    for course in courses:
                        print(f"\n[DIAGNÓSTICO] {course.title}")
                        await navigator.prepare_course_page(page, course)
                        await navigator.save_page_diagnostics(
                            page, f"course_{course.course_id}_expanded"
                        )
                    await context.close()
                    print("\nDiagnóstico completado. No se descargó ningún archivo.")
                    return 0

                downloader = AuthenticatedDownloader(
                    context=context,
                    config=self.config,
                    output_root=output_root,
                    manifest=manifest,
                    unresolved_csv=unresolved_csv,
                )

                for index, course in enumerate(courses, start=1):
                    print(f"\n[{index}/{len(courses)}] Explorando: {course.title}")
                    course_dir = output_root / course_folder_name(course.title, self.config.academic_year)
                    candidates = await navigator.discover_file_candidates(page, course)
                    print(f"  Enlaces candidatos: {len(candidates)}")
                    for candidate in candidates:
                        if await downloader.download_candidate(candidate, course_dir):
                            downloaded_count += 1

                await context.close()
        finally:
            manifest.close()

        print("\n===============================================")
        print(f"Archivos nuevos descargados: {downloaded_count}")
        print(f"Biblioteca: {output_root}")
        if unresolved_csv.exists():
            print(f"Enlaces que requieren adaptación: {unresolved_csv}")
        print("===============================================")
        return 0

    @staticmethod
    def _write_courses_report(diagnostics_dir: Path, courses: list) -> None:
        payload = [
            {"title": course.title, "url": course.url, "course_id": course.course_id}
            for course in courses
        ]
        (diagnostics_dir / "cursos_detectados.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
