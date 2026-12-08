import zipfile

import pytest

from ai.classifier import (
    ai_classify,
    classify_by_content_signature,
    classify_by_date_pattern,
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
    assert classify_by_semantic_pattern("a_gif_notes.txt") is None


def test_social_semantic_rule_matches_explicit_platform_token():
    result = classify_by_semantic_pattern("instagram_export.zip")
    assert result == {
        "category": "Images_Web",
        "subfolder": "Мемы_Соцсети",
        "priority": 55,
    }



@pytest.mark.parametrize(
    ("filename", "category", "subfolder", "priority"),
    [
        ("Договор_аренды_2026.pdf", "Docs", "Договоры", 90),
        ("invoice_2026_12.pdf", "Docs", "Счета", 85),
        ("IMG_2026_12_08.jpg", "Photos_RAW", None, 50),
        ("TYANDA_Master_Mix_122.wav", "Audio_Pro", "Проекты", 50),
        ("Проект_музыки.wav", "Audio_Pro", "Проекты", 50),
        ("backup_2026_12.zip", "Archives", "Бэкапы", 50),
        ("manual_windows.pdf", "EBooks", "Учебная", 45),
    ],
)
def test_semantic_classifier_covers_representative_real_world_names(
    filename, category, subfolder, priority
):
    assert classify_by_semantic_pattern(filename) == {
        "category": category,
        "subfolder": subfolder,
        "priority": priority,
    }


def test_higher_priority_semantic_rule_wins_when_multiple_rules_match():
    result = classify_by_semantic_pattern("contract_report_2026.pdf")

    assert result == {
        "category": "Docs",
        "subfolder": "Договоры",
        "priority": 90,
    }


@pytest.mark.parametrize(
    ("filename", "category"),
    [
        ("vacation_2026-12-08.jpg", "Photos_RAW"),
        ("scan_08.12.2026.png", "Photos_RAW"),
        ("report_2026-12.pdf", "Docs"),
    ],
)
def test_date_classifier_recognizes_supported_date_shapes(filename, category):
    assert classify_by_date_pattern(filename) == {
        "category": category,
        "subfolder": None,
    }


@pytest.mark.parametrize(
    "filename",
    [
        "scan_08.12.2026.pdf",
        "audio_2026-12-08.wav",
        "video_2026-12-08.mp4",
        "backup_2026-12.zip",
    ],
)
def test_date_alone_does_not_route_non_image_non_document_types_to_photos(filename):
    assert classify_by_date_pattern(filename) is None


def test_dated_text_document_is_classified_as_docs(tmp_path):
    path = tmp_path / "Документ_2026-12-08.txt"
    path.write_text("plain text document", encoding="utf-8")

    result = ai_classify(path.name, str(path), {})

    assert result == {"category": "Docs", "subfolder": None}


@pytest.mark.parametrize(
    ("filename", "header", "category"),
    [
        ("unknown.bin", b"%PDF-1.7", "Docs"),
        ("image.data", b"\x89PNG\r\n\x1a\n", "Images_Web"),
        ("audio.data", b"ID3\x04\x00" + b"\x00" * 24, "Audio_Pro"),
        ("video-18.data", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 20, "Video_Source"),
        ("video-1c.data", b"\x00\x00\x00\x1cftypmp42" + b"\x00" * 20, "Video_Source"),
        ("wave.data", b"RIFF" + b"\x00" * 4 + b"WAVE" + b"\x00" * 20, "Audio_Pro"),
        ("webp.data", b"RIFF" + b"\x00" * 4 + b"WEBP" + b"\x00" * 20, "Images_Web"),
        ("avi.data", b"RIFF" + b"\x00" * 4 + b"AVI " + b"\x00" * 20, "Video_Source"),
        ("tiff-be.data", b"MM\x00\x2a" + b"\x00" * 28, "Photos_RAW"),
        ("tiff-le.data", b"II\x2a\x00" + b"\x00" * 28, "Photos_RAW"),
    ],
)
def test_content_signatures_classify_common_formats_without_trusting_extension(
    tmp_path, filename, header, category
):
    path = tmp_path / filename
    path.write_bytes(header)

    result = classify_by_content_signature(str(path))

    assert result == {"category": category, "subfolder": None}


def test_semantic_rule_precedes_content_signature_when_both_match(tmp_path):
    path = tmp_path / "invoice.pdf"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 24)

    result = ai_classify(path.name, str(path), {})

    assert result == {
        "category": "Docs",
        "subfolder": "Счета",
        "priority": 85,
    }

def test_music_project_name_beats_generic_archive_project_pattern(tmp_path):
    path = tmp_path / "Проект_музыки.wav"
    path.write_bytes(b"RIFF" + b"\x00" * 4 + b"WAVE" + b"\x00" * 20)

    result = ai_classify(path.name, str(path), {})

    assert result == {
        "category": "Audio_Pro",
        "subfolder": "Проекты",
        "priority": 50,
    }


def test_generic_project_zip_remains_an_archive():
    result = classify_by_semantic_pattern("Проект_резервной_копии.zip")

    assert result == {
        "category": "Archives",
        "subfolder": "Проекты",
        "priority": 45,
    }

