from blackboard_archiver.utils import (
    filename_from_content_disposition,
    sanitize_filename,
    url_has_allowed_extension,
)


def test_sanitize_windows_filename() -> None:
    assert sanitize_filename('Tema 1: redes?.pdf') == 'Tema 1_ redes_.pdf'


def test_content_disposition_utf8() -> None:
    value = "attachment; filename*=UTF-8''Presentaci%C3%B3n%20final.pptx"
    assert filename_from_content_disposition(value) == "Presentación final.pptx"


def test_allowed_extension_ignores_query() -> None:
    assert url_has_allowed_extension("https://x.test/a/tema.pdf?token=1", [".pdf"])


def test_choose_filename_prefers_visible_blackboard_title():
    from blackboard_archiver.downloader import AuthenticatedDownloader
    from blackboard_archiver.models import FileCandidate

    candidate = FileCandidate(
        course_title="Cálculo",
        source_page="https://upch.blackboard.com/ultra/courses/_1/outline",
        label="Horario y Salones.pdf",
        url="https://upch.blackboard.com/bbcswebdav/pid-1-dt-content-rid-2/xid-2",
        section_path=("Información del curso",),
    )
    assert AuthenticatedDownloader._choose_filename(
        candidate, None, "application/pdf"
    ) == "Horario y Salones.pdf"


def test_choose_filename_adds_extension_from_content_type():
    from blackboard_archiver.downloader import AuthenticatedDownloader
    from blackboard_archiver.models import FileCandidate

    candidate = FileCandidate(
        course_title="Cálculo",
        source_page="https://upch.blackboard.com/ultra/courses/_1/outline",
        label="Sílabo",
        url="https://upch.blackboard.com/bbcswebdav/pid-1-dt-content-rid-2/xid-2",
    )
    assert AuthenticatedDownloader._choose_filename(
        candidate, None, "application/pdf"
    ) == "Sílabo.pdf"
