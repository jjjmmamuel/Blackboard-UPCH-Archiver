from blackboard_archiver.blackboard import BlackboardNavigator


def test_merge_section_paths_keeps_nested_structure():
    assert BlackboardNavigator._merge_section_paths(
        ("Material del Curso", "Tópicos de Cálculo"),
        ("Semana 1",),
    ) == ("Material del Curso", "Tópicos de Cálculo", "Semana 1")


def test_merge_section_paths_avoids_duplicate_prefix():
    assert BlackboardNavigator._merge_section_paths(
        ("Material del Curso",),
        ("Material del Curso", "Tópicos de Cálculo"),
    ) == ("Material del Curso", "Tópicos de Cálculo")


def test_document_section_path_appends_document_name():
    assert BlackboardNavigator._document_section_path(
        ("Material del Curso", "Semana 1"),
        "Clase 01",
    ) == ("Material del Curso", "Semana 1", "Clase 01")


def test_document_section_path_does_not_duplicate_last_segment():
    assert BlackboardNavigator._document_section_path(
        ("Material del Curso", "Clase 01"),
        "Clase 01",
    ) == ("Material del Curso", "Clase 01")


def test_course_title_prefers_human_name_over_code():
    parent = "C7306-20261_G_1\nCALCULO INTEGRAL PARA INGENIERIA\nAbierto"
    assert BlackboardNavigator._best_course_title(
        "C7306-20261_G_1", parent, "2026"
    ) == "CALCULO INTEGRAL PARA INGENIERIA"


def test_origin_for_upch():
    assert BlackboardNavigator._origin("https://upch.blackboard.com/ultra/course") == "https://upch.blackboard.com"


def test_bbcswebdav_is_direct_file_url():
    from blackboard_archiver.config import AppConfig

    navigator = BlackboardNavigator.__new__(BlackboardNavigator)
    navigator.config = AppConfig()
    assert navigator._is_direct_file_url(
        "https://upch.blackboard.com/bbcswebdav/pid-123-dt-content-rid-456/xid-456"
    )


def test_only_exact_document_pages_are_followed():
    course_id = "_38499_1"
    assert BlackboardNavigator._is_course_document_url(
        "https://upch.blackboard.com/ultra/courses/_38499_1/outline/edit/document/_1251362_1?courseId=_38499_1&view=content&state=view",
        course_id,
    )


def test_messages_and_sidebar_pages_are_not_followed():
    course_id = "_38499_1"
    rejected = [
        "https://upch.blackboard.com/ultra/courses/_38499_1/outline/message?courseId=_38499_1",
        "https://upch.blackboard.com/ultra/courses/_38499_1/outline/edit/document/_1299289_1/message?courseId=_38499_1",
        "https://upch.blackboard.com/ultra/courses/_38499_1/outline/roster",
        "https://upch.blackboard.com/ultra/courses/_38499_1/outline/attendanceGrade?courseId=_38499_1",
        "https://upch.blackboard.com/ultra/courses/_38499_1/outline/booksAndTools?parentId=_1193450_1",
    ]
    assert all(
        not BlackboardNavigator._is_course_document_url(url, course_id)
        for url in rejected
    )


def test_esilabo_generate_pdf_is_direct_file_url():
    from blackboard_archiver.config import AppConfig

    navigator = BlackboardNavigator.__new__(BlackboardNavigator)
    navigator.config = AppConfig()
    assert navigator._is_direct_file_url(
        "https://intranet.upch.edu.pe/esilabo/esilabo/overview/generarPDF/id/5846"
    )
