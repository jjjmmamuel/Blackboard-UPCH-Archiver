from __future__ import annotations

import hashlib
import mimetypes
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlparse


WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def sanitize_filename(value: str, fallback: str = "archivo", max_length: int = 180) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = re.sub(r"[<>:\"/\\|?*\x00-\x1f]", "_", value)
    value = normalize_space(value).rstrip(". ")
    if not value:
        value = fallback

    path = Path(value)
    stem, suffix = path.stem, path.suffix
    if stem.upper() in WINDOWS_RESERVED:
        stem = f"_{stem}"

    max_stem = max(1, max_length - len(suffix))
    return f"{stem[:max_stem]}{suffix}".rstrip(". ")


def course_folder_name(title: str, year: str) -> str:
    title = normalize_space(title)
    if not title:
        title = f"Curso_{year}"
    return sanitize_filename(title, fallback=f"Curso_{year}")


def filename_from_content_disposition(header: str | None) -> str | None:
    if not header:
        return None
    match = re.search(r"filename\*=UTF-8''([^;]+)", header, flags=re.I)
    if match:
        return sanitize_filename(unquote(match.group(1)))
    match = re.search(r'filename="?([^";]+)"?', header, flags=re.I)
    if match:
        return sanitize_filename(match.group(1).strip())
    return None


def filename_from_url(url: str) -> str | None:
    path = unquote(urlparse(url).path)
    name = Path(path).name
    if not name or "." not in name:
        return None
    return sanitize_filename(name)


def extension_from_content_type(content_type: str | None) -> str:
    if not content_type:
        return ""
    mime = content_type.split(";", 1)[0].strip().lower()
    special = {
        "application/pdf": ".pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
        "application/zip": ".zip",
    }
    return special.get(mime) or mimetypes.guess_extension(mime) or ""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    for index in range(2, 10_000):
        candidate = path.with_name(f"{path.stem} ({index}){path.suffix}")
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"No se pudo generar un nombre único para {path.name}")


def url_has_allowed_extension(url: str, extensions: list[str]) -> bool:
    path = urlparse(url).path.lower()
    return any(path.endswith(extension.lower()) for extension in extensions)
