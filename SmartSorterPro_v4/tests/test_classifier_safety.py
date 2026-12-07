import zipfile

from ai.classifier import (
    ai_classify,
    classify_by_content_signature,
    classify_by_semantic_pattern,
)


def test_office_open_xml_documents_are_not_classified_as_archives(tmp_path):
    cases = {
        "document.docx": "word/document.xml",
        "workbook.xlsx": "xl/workbook.xml",
        "slides.pptx": "ppt/presentation.xml",
    }
    for filename, member in cases.items():
        path = tmp_path / filename
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr(member, "content")
        assert classify_by_content_signature(str(path)) == {
            "category": "Docs", "subfolder": None
        }


def test_regular_zip_remains_an_archive(tmp_path):
    path = tmp_path / "backup.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("data.bin", b"data")
    assert classify_by_content_signature(str(path))["category"] == "Archives"


def test_ole_compound_file_is_not_guessed_to_be_msi(tmp_path):
    path = tmp_path / "legacy-office.doc"
    path.write_bytes(bytes.fromhex("D0 CF 11 E0 A1 B1 1A E1") + b"\0" * 64)
    assert classify_by_content_signature(str(path)) is None


def test_act_pattern_does_not_match_inside_another_word():
    assert classify_by_semantic_pattern("kontakt_scan.pdf") is None
    assert classify_by_semantic_pattern("акт_приёмки.pdf")["subfolder"] == "Акты"


def test_classifier_feature_flags_are_respected(tmp_path):
    path = tmp_path / "акт_2026.pdf"
    path.write_bytes(b"%PDF-1.7")
    result = ai_classify(
        path.name,
        str(path),
        {},
        {"use_semantic_patterns": False, "use_date_patterns": False,
         "use_content_signatures": False},
    )
    assert result is None

def test_social_semantic_rules_do_not_match_inside_unrelated_words():
    assert classify_by_semantic_pattern("installer.exe") is None
    assert classify_by_semantic_pattern("gift_card.pdf") is None
    assert classify_by_semantic_pattern("a_gif_export_notes.txt") is None


def test_social_semantic_rule_matches_explicit_platform_token():
    result = classify_by_semantic_pattern("instagram_export.zip")
    assert result == {
        "category": "Images_Web",
        "subfolder": "Мемы_Соцсети",
        "priority": 40,
    }
