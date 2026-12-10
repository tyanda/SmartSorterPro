import json

import pytest

from core import config_loader
from core.config_editor import (
    BUILTIN_CATEGORIES,
    ConfigEditError,
    add_category,
    build_category_candidate,
    delete_category,
    rename_category,
    update_category,
    validate_editable_config,
)
from core import sorter


def sample_config():
    return {
        "extensions": {"CustomDocs": [".pdf", ".txt"], "CustomImages": [".jpg"]},
        "folder_aliases": {"CustomDocs": ["Документы"], "CustomImages": ["Фото"]},
        "name_patterns": {"CustomDocs": ["invoice"], "CustomImages": ["screenshot"]},
        "date_sort_categories": ["CustomImages"],
        "unknown_future_setting": {"enabled": True},
    }


def test_default_config_has_no_duplicate_extension_owners():
    owners = {}
    duplicates = []
    for category, extensions in config_loader.DEFAULT_CONFIG["extensions"].items():
        for extension in extensions:
            key = extension.casefold()
            if key in owners and owners[key] != category:
                duplicates.append((extension, owners[key], category))
            owners[key] = category
    assert duplicates == []


def test_duplicate_extension_classifier_precedence_is_first_configured_category(
    tmp_path, monkeypatch
):
    config = {
        "extensions": {"First": [".dup"], "Second": [".dup"]},
        "folder_aliases": {},
        "name_patterns": {},
        "date_sort_categories": [],
        "dedup": {"sample_size_mb": 1},
        "ai_classification": {"enabled": False},
        "protect_projects": False,
    }
    source = tmp_path / "ambiguous.dup"
    source.write_bytes(b"fixture")
    monkeypatch.setattr(sorter, "get_config", lambda: config)
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _path: False)

    from core.sort_plan import build_sort_plan
    plan = build_sort_plan(str(tmp_path))

    assert plan.rows[0].category == "First"
    assert plan.rows[0].destination_path == str(tmp_path / "First" / "ambiguous.dup")


def test_add_category_updates_all_maps_without_mutating_original():
    original = sample_config()

    candidate = add_category(
        original,
        "Audio",
        extensions=[".wav", ".FLAC"],
        folder_aliases=["Музыка"],
        name_patterns=["voice_note"],
        date_sort=True,
    )

    assert "Audio" not in original["extensions"]
    assert candidate["extensions"]["Audio"] == [".wav", ".flac"]
    assert candidate["folder_aliases"]["Audio"] == ["Музыка"]
    assert candidate["name_patterns"]["Audio"] == ["voice_note"]
    assert candidate["date_sort_categories"] == ["CustomImages", "Audio"]
    assert candidate["unknown_future_setting"] == {"enabled": True}


def test_rename_category_updates_every_reference_and_preserves_unknown_keys():
    candidate = rename_category(sample_config(), "CustomDocs", "Documents")

    assert "CustomDocs" not in candidate["extensions"]
    assert candidate["extensions"]["Documents"] == [".pdf", ".txt"]
    assert candidate["folder_aliases"]["Documents"] == ["Документы"]
    assert candidate["name_patterns"]["Documents"] == ["invoice"]
    assert candidate["date_sort_categories"] == ["CustomImages"]
    assert candidate["unknown_future_setting"] == {"enabled": True}


def test_rename_category_updates_date_sort_reference():
    config = sample_config()
    config["date_sort_categories"] = ["CustomDocs", "CustomImages"]

    candidate = rename_category(config, "CustomDocs", "Documents")

    assert candidate["date_sort_categories"] == ["Documents", "CustomImages"]


def test_delete_category_removes_all_references():
    config = sample_config()
    config["date_sort_categories"] = ["CustomDocs", "CustomImages"]

    candidate = delete_category(config, "CustomDocs")

    assert "CustomDocs" not in candidate["extensions"]
    assert "CustomDocs" not in candidate["folder_aliases"]
    assert "CustomDocs" not in candidate["name_patterns"]
    assert candidate["date_sort_categories"] == ["CustomImages"]
    assert candidate["unknown_future_setting"] == {"enabled": True}


def test_builtin_categories_keep_stable_names():
    config = config_loader.DEFAULT_CONFIG
    assert "Docs" in BUILTIN_CATEGORIES
    with pytest.raises(ConfigEditError):
        rename_category(config, "Docs", "Documents")
    with pytest.raises(ConfigEditError):
        delete_category(config, "Docs")


def test_update_builtin_category_rules_is_allowed():
    candidate = update_category(
        config_loader.DEFAULT_CONFIG,
        "Docs",
        extensions=[".pdf", ".docx"],
        folder_aliases=["Документы"],
        name_patterns=["invoice"],
        date_sort=False,
    )

    assert candidate["extensions"]["Docs"] == [".pdf", ".docx"]


def test_update_category_replaces_only_selected_rules():
    original = sample_config()
    candidate = update_category(
        original,
        "CustomDocs",
        extensions=[".PDF", ".docx"],
        folder_aliases=["Documents"],
        name_patterns=["contract", "invoice"],
        date_sort=True,
    )

    assert candidate["extensions"]["CustomDocs"] == [".pdf", ".docx"]
    assert candidate["folder_aliases"]["CustomDocs"] == ["Documents"]
    assert candidate["name_patterns"]["CustomDocs"] == ["contract", "invoice"]
    assert candidate["date_sort_categories"] == ["CustomImages", "CustomDocs"]
    assert original["extensions"]["CustomDocs"] == [".pdf", ".txt"]


def test_build_candidate_can_rename_and_edit_in_one_transaction():
    candidate = build_category_candidate(
        sample_config(),
        "CustomDocs",
        "Documents",
        extensions=[".pdf"],
        folder_aliases=["Files"],
        name_patterns=["agreement"],
        date_sort=False,
    )

    assert candidate["extensions"]["Documents"] == [".pdf"]
    assert candidate["folder_aliases"]["Documents"] == ["Files"]
    assert candidate["name_patterns"]["Documents"] == ["agreement"]
    assert "Documents" not in candidate["date_sort_categories"]


def test_custom_category_deletion_survives_config_reload(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config_loader, "CONFIG_PATH", str(path))
    monkeypatch.setattr(config_loader, "_config_cache", None)

    initial = config_loader.get_config()
    with_custom = add_category(initial, "UserAudio", extensions=[".useraudio"])
    assert config_loader.save_config(with_custom)
    assert "UserAudio" in config_loader.reload_config()["extensions"]

    without_custom = delete_category(config_loader.get_config(), "UserAudio")
    assert config_loader.save_config(without_custom)
    reloaded = config_loader.reload_config()

    assert "UserAudio" not in reloaded["extensions"]
    assert "Docs" in reloaded["extensions"]


@pytest.mark.parametrize(
    "name",
    ["", " leading", "trailing ", ".", "..", "../escape", r"bad\\name", "CON", "name."],
)
def test_add_category_rejects_unsafe_or_invalid_names(name):
    with pytest.raises(ConfigEditError):
        add_category(sample_config(), name, extensions=[".custom"])


def test_add_category_rejects_existing_name_case_insensitively():
    with pytest.raises(ConfigEditError):
        add_category(sample_config(), "customdocs", extensions=[".new"])


def test_duplicate_extensions_are_rejected_as_ambiguous():
    config = sample_config()
    config["extensions"]["CustomImages"].append(".PDF")

    errors = validate_editable_config(config)

    assert any(
        "Расширение" in error and "CustomDocs" in error and "CustomImages" in error
        for error in errors
    )
    with pytest.raises(ConfigEditError):
        update_category(
            config,
            "CustomDocs",
            extensions=[".pdf", ".txt"],
            folder_aliases=["Документы"],
            name_patterns=["invoice"],
            date_sort=False,
        )


def test_duplicate_name_patterns_across_categories_are_rejected():
    config = sample_config()
    config["name_patterns"]["CustomImages"].append("INVOICE")

    assert any("Правило имени" in error for error in validate_editable_config(config))


@pytest.mark.parametrize("extension", ["pdf", ".", "jpg/png", ".tar.gz", "no-dot"])
def test_invalid_extension_syntax_is_rejected(extension):
    with pytest.raises(ConfigEditError):
        add_category(sample_config(), "New", extensions=[extension])


def test_empty_pattern_and_unsafe_alias_are_rejected():
    with pytest.raises(ConfigEditError):
        add_category(sample_config(), "New", name_patterns=["  "])
    with pytest.raises(ConfigEditError):
        add_category(
            sample_config(), "New", extensions=[".new"],
            folder_aliases=["../outside"],
        )


def test_date_sort_must_reference_an_existing_category():
    config = sample_config()
    config["date_sort_categories"] = ["Missing"]

    assert any("не существует" in error for error in validate_editable_config(config))


def test_malformed_existing_maps_are_reported_without_mutation():
    config = sample_config()
    config["extensions"] = ["not", "a", "mapping"]
    before = dict(config)

    errors = validate_editable_config(config)

    assert any("extensions" in error for error in errors)
    assert config == before
