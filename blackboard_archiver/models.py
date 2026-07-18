from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Course:
    title: str
    url: str
    course_id: str


@dataclass(frozen=True, slots=True)
class FileCandidate:
    course_title: str
    source_page: str
    label: str
    url: str
    section_path: tuple[str, ...] = ()
