from __future__ import annotations

import json
import os
import string
from dataclasses import asdict, dataclass, field
from pathlib import Path


DEFAULT_EXTENSIONS = [
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".csv",
    ".txt", ".rtf", ".zip", ".rar", ".7z", ".png", ".jpg", ".jpeg",
    ".gif", ".svg", ".mp3", ".wav", ".mp4", ".mov", ".mkv", ".py",
    ".java", ".c", ".cpp", ".h", ".sql", ".ipynb", ".json", ".xml",
]


@dataclass(slots=True)
class AppConfig:
    blackboard_url: str = "https://upch.blackboard.com/?new_loc=%2Fultra%2F"
    courses_url: str = "https://upch.blackboard.com/ultra/course"
    academic_year: str = "2026"
    output_directory: str = "AUTO"
    headless: bool = False
    slow_mo_ms: int = 0
    timeout_ms: int = 45_000
    max_scroll_rounds: int = 30
    max_expand_controls: int = 260
    max_document_pages_per_course: int = 120
    document_navigation_timeout_ms: int = 12_000
    document_render_wait_ms: int = 700
    download_all_file_types: bool = True
    allowed_extensions: list[str] = field(default_factory=lambda: DEFAULT_EXTENSIONS.copy())

    @classmethod
    def load(cls, path: Path) -> "AppConfig":
        if not path.exists():
            config = cls()
            config.save(path)
            return config
        raw = json.loads(path.read_text(encoding="utf-8"))
        valid = {field_name for field_name in cls.__dataclass_fields__}
        filtered = {key: value for key, value in raw.items() if key in valid}
        return cls(**filtered)

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")

    def resolve_output_directory(self) -> Path:
        if self.output_directory and self.output_directory.upper() != "AUTO":
            return Path(os.path.expandvars(os.path.expanduser(self.output_directory))).resolve()

        drive = detect_google_drive_root()
        if drive:
            return drive / "UPCH" / "Blackboard" / self.academic_year
        return Path.home() / "Downloads" / "UPCH_Blackboard" / self.academic_year


def detect_google_drive_root() -> Path | None:
    """Busca ubicaciones comunes de Google Drive para escritorio en Windows."""
    candidates: list[Path] = []

    for env_name in ("GOOGLE_DRIVE", "GoogleDrive", "GOOGLEDRIVE"):
        value = os.environ.get(env_name)
        if value:
            candidates.append(Path(value))

    home = Path.home()
    candidates.extend(
        [
            home / "Google Drive" / "Mi unidad",
            home / "Google Drive" / "My Drive",
            home / "Mi unidad",
            home / "My Drive",
        ]
    )

    if os.name == "nt":
        for letter in string.ascii_uppercase[3:]:
            root = Path(f"{letter}:\\")
            candidates.extend([root / "Mi unidad", root / "My Drive"])

    for candidate in candidates:
        try:
            if candidate.exists() and candidate.is_dir():
                return candidate.resolve()
        except OSError:
            continue
    return None
