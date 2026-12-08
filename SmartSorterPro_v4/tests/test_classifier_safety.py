import zipfile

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


def test_container_signatures_use_real_format_offsets(tmp_path):
    cases = {
        "image.webp": (b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"VP8 ", "Images_Web"),
        "video.avi": (b"RIFF" + b"\x00\x00\x00\x00" + b"AVI " + b"\x00" * 20, "Video_Source"),
        "audio.wav": (b"RIFF" + b"\x00\x00\x00\x00" + b"WAVE" + b"fmt " + b"\x00" * 16, "Audio_Pro"),
        "clip.mp4": (b"\x00\x00\x00\x18ftypisom" + b"\x00" * 16, "Video_Source"),
        "big-endian.tif": (b"MM\x00\x2a" + b"\x00" * 28, "Photos_RAW"),
        "little-endian.tif": (b"II\x2a\x00" + b"\x00" * 28, "Photos_RAW"),
    }
    for filename, (header, expected_category) in cases.items():
        path = tmp_path / filename
        path.write_bytes(header)
        result = classify_by_content_signature(str(path))
        assert result == {"category": expected_category, "subfolder": None}


def test_date_heuristics_respect_file_type():
    assert classify_by_date_pattern("IMG_2025_06_15.jpg") == {
        "category": "Photos_RAW", "subfolder": None
    }
    assert classify_by_date_pattern("2025-06_report.pdf") == {
        "category": "Docs", "subfolder": None
    }
    assert classify_by_date_pattern("2025-06-15_song.wav") is None
    assert classify_by_date_pattern("2025-06-15_clip.mp4") is None


def test_flp_and_sesx_extensions_have_one_authoritative_category():
    from core.config_loader import DEFAULT_CONFIG

    extensions = DEFAULT_CONFIG["extensions"]
    assert ".flp" in extensions["Music_Projects"]
    assert ".flp" not in extensions["Audio_Pro"]
    assert ".sesx" in extensions["Adobe_Projects"]
    assert ".sesx" not in extensions["Music_Projects"]


def test_m4a_ftyp_container_is_classified_as_audio(tmp_path):
    path = tmp_path / "voice.m4a"
    path.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"\x00" * 16)
    assert classify_by_content_signature(str(path)) == {
        "category": "Audio_Pro", "subfolder": None
    }
