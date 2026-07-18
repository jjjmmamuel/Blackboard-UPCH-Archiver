from __future__ import annotations

import asyncio
import csv
import shutil
from pathlib import Path

from playwright.async_api import BrowserContext

from .config import AppConfig
from .manifest import Manifest
from .models import FileCandidate
from .utils import (
    ensure_unique_path,
    extension_from_content_type,
    filename_from_content_disposition,
    filename_from_url,
    sanitize_filename,
    sha256_file,
)


class AuthenticatedDownloader:
    def __init__(
        self,
        context: BrowserContext,
        config: AppConfig,
        output_root: Path,
        manifest: Manifest,
        unresolved_csv: Path,
    ) -> None:
        self.context = context
        self.config = config
        self.output_root = output_root
        self.manifest = manifest
        self.unresolved_csv = unresolved_csv
        self.unresolved_csv.parent.mkdir(parents=True, exist_ok=True)

    async def download_candidate(self, candidate: FileCandidate, course_directory: Path) -> bool:
        target_directory = self._target_directory(course_directory, candidate.section_path)
        existing_path = self.manifest.local_path(candidate.url)
        if existing_path and existing_path.exists():
            await self._organize_existing_file(candidate, existing_path, target_directory)
            return False

        try:
            response = await self.context.request.get(
                candidate.url,
                timeout=self.config.timeout_ms,
                fail_on_status_code=False,
            )
        except Exception as exc:
            self._record_unresolved(candidate, f"request_error: {type(exc).__name__}: {exc}")
            print(f"  [PENDIENTE] {candidate.label}: error de solicitud")
            return False

        if not response.ok:
            self._record_unresolved(candidate, f"http_{response.status}")
            print(f"  [PENDIENTE] {candidate.label}: HTTP {response.status}")
            return False

        headers = {key.lower(): value for key, value in response.headers.items()}
        content_type = headers.get("content-type", "").lower()
        disposition = headers.get("content-disposition")

        if self._looks_like_web_page(content_type, disposition):
            self._record_unresolved(candidate, f"not_a_binary_file: {content_type}")
            print(f"  [PENDIENTE] {candidate.label}: el enlace abre una vista, no el archivo directo")
            return False

        filename = self._choose_filename(candidate, disposition, content_type)

        target_directory.mkdir(parents=True, exist_ok=True)
        destination = ensure_unique_path(target_directory / filename)
        body = await response.body()
        await asyncio.to_thread(destination.write_bytes, body)
        digest = await asyncio.to_thread(sha256_file, destination)

        self.manifest.record(
            source_url=candidate.url,
            course_title=candidate.course_title,
            local_path=destination,
            filename=destination.name,
            size_bytes=len(body),
            sha256=digest,
        )
        section = " / ".join(candidate.section_path)
        suffix = f" -> {section}" if section else ""
        print(f"  [DESCARGADO] {destination.name} ({len(body) / 1024:.1f} KB){suffix}")
        return True


    @staticmethod
    def _choose_filename(
        candidate: FileCandidate, disposition: str | None, content_type: str
    ) -> str:
        """Elige un nombre humano aunque la URL Blackboard termine en ``xid-...``."""
        from_header = filename_from_content_disposition(disposition)
        label = sanitize_filename(candidate.label, fallback="archivo")
        from_url = filename_from_url(candidate.url)

        label_suffix = Path(label).suffix
        label_looks_like_file = bool(
            label_suffix
            and len(label_suffix) <= 12
            and label_suffix[1:].isalnum()
            and not label_suffix[1:].isdigit()
        )

        if from_header:
            filename = from_header
        elif label_looks_like_file:
            filename = label
        elif from_url:
            filename = from_url
        else:
            filename = label

        detected_extension = extension_from_content_type(content_type)
        suffix = Path(filename).suffix
        suffix_is_probable = bool(
            suffix
            and len(suffix) <= 12
            and suffix[1:].isalnum()
            and not suffix[1:].isdigit()
        )
        if not suffix_is_probable and detected_extension:
            filename += detected_extension
        return sanitize_filename(filename)

    async def _organize_existing_file(
        self, candidate: FileCandidate, existing_path: Path, target_directory: Path
    ) -> None:
        if existing_path.parent.resolve() == target_directory.resolve():
            print(f"  [OMITIDO] Ya descargado: {candidate.label}")
            return

        # La v0.1 guardaba archivos en la raíz del curso. La v0.2 los recoloca en su sección.
        if not candidate.section_path:
            print(f"  [OMITIDO] Ya descargado: {candidate.label}")
            return

        target_directory.mkdir(parents=True, exist_ok=True)
        destination = ensure_unique_path(target_directory / existing_path.name)
        await asyncio.to_thread(shutil.move, str(existing_path), str(destination))
        self.manifest.update_local_path(candidate.url, destination)
        print(f"  [ORGANIZADO] {destination.name} -> {' / '.join(candidate.section_path)}")

    @staticmethod
    def _target_directory(course_directory: Path, section_path: tuple[str, ...]) -> Path:
        target = course_directory
        previous = ""
        for segment in section_path[:8]:
            safe = sanitize_filename(segment, fallback="Sección", max_length=70)
            if not safe or safe.casefold() == previous.casefold():
                continue
            target /= safe
            previous = safe
        return target

    @staticmethod
    def _looks_like_web_page(content_type: str, disposition: str | None) -> bool:
        if disposition and "attachment" in disposition.lower():
            return False
        return any(token in content_type for token in ("text/html", "application/xhtml", "application/json"))

    def _record_unresolved(self, candidate: FileCandidate, reason: str) -> None:
        new_file = not self.unresolved_csv.exists()
        with self.unresolved_csv.open("a", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            if new_file:
                writer.writerow(
                    ["curso", "secciones", "etiqueta", "url", "pagina_origen", "motivo"]
                )
            writer.writerow(
                [
                    candidate.course_title,
                    " / ".join(candidate.section_path),
                    candidate.label,
                    candidate.url,
                    candidate.source_page,
                    reason,
                ]
            )
