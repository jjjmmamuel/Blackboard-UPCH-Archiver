from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class Manifest:
    def __init__(self, database_path: Path) -> None:
        database_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(database_path)
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS downloads (
                source_url TEXT PRIMARY KEY,
                course_title TEXT NOT NULL,
                local_path TEXT NOT NULL,
                filename TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                downloaded_at TEXT NOT NULL
            )
            """
        )
        self.connection.commit()

    def local_path(self, source_url: str) -> Path | None:
        row = self.connection.execute(
            "SELECT local_path FROM downloads WHERE source_url = ?", (source_url,)
        ).fetchone()
        return Path(row[0]) if row else None

    def already_downloaded(self, source_url: str) -> bool:
        path = self.local_path(source_url)
        return bool(path and path.exists())

    def update_local_path(self, source_url: str, local_path: Path) -> None:
        self.connection.execute(
            "UPDATE downloads SET local_path = ?, filename = ? WHERE source_url = ?",
            (str(local_path), local_path.name, source_url),
        )
        self.connection.commit()

    def record(
        self,
        *,
        source_url: str,
        course_title: str,
        local_path: Path,
        filename: str,
        size_bytes: int,
        sha256: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT OR REPLACE INTO downloads
            (source_url, course_title, local_path, filename, size_bytes, sha256, downloaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source_url,
                course_title,
                str(local_path),
                filename,
                size_bytes,
                sha256,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()
