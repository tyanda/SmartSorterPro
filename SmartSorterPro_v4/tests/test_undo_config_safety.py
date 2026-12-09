import json
import os

import pytest

from core import undo
from core import config_loader


@pytest.mark.parametrize("unsafe", [
    "../outside.txt",
    os.path.join("..", "outside.txt"),
    os.path.abspath("outside.txt"),
])
def test_undo_rejects_paths_outside_root_before_moving_anything(tmp_path, unsafe):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("do not touch", encoding="utf-8")
    destination = root / "Sorted" / "inside.txt"
    destination.parent.mkdir()
    destination.write_text("sorted data", encoding="utf-8")
    log = root / "sort_log.json"
    log.write_text(json.dumps({"moves": [[unsafe, "Sorted/inside.txt"]], "failed": []}), encoding="utf-8")

    assert undo.undo_sorting(str(root)) == (0, 1)
    assert outside.read_text(encoding="utf-8") == "do not touch"
    assert destination.read_text(encoding="utf-8") == "sorted data"
    assert log.exists()


def test_undo_rejects_symlink_that_resolves_outside_root(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "payload.txt").write_text("keep", encoding="utf-8")
    link = root / "linked"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")
    log = root / "sort_log.json"
    log.write_text(json.dumps({"moves": [["restored.txt", "linked/payload.txt"]]}), encoding="utf-8")

    assert undo.undo_sorting(str(root)) == (0, 1)
    assert (outside / "payload.txt").read_text(encoding="utf-8") == "keep"
    assert log.exists()


@pytest.mark.parametrize("payload", ["[]", "null", '"text"', "42"])
def test_undo_rejects_non_object_journal(tmp_path, payload):
    log = tmp_path / "sort_log.json"
    log.write_text(payload, encoding="utf-8")

    assert undo.undo_sorting(str(tmp_path)) == (0, 1)
    assert log.exists()


def test_config_non_object_root_falls_back_to_defaults(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(config_loader, "CONFIG_PATH", str(path))
    monkeypatch.setattr(config_loader, "_config_cache", None)

    loaded = config_loader.get_config()

    assert loaded["extensions"] == config_loader.DEFAULT_CONFIG["extensions"]


def test_user_settings_non_object_root_returns_empty_dict(tmp_path, monkeypatch):
    path = tmp_path / "user_settings.json"
    path.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(config_loader, "USER_CONFIG_PATH", path)

    assert config_loader.load_user_settings() == {}


def test_user_settings_are_saved_as_valid_json_atomically(tmp_path, monkeypatch):
    path = tmp_path / "nested" / "user_settings.json"
    monkeypatch.setattr(config_loader, "USER_CONFIG_PATH", path)

    assert config_loader.save_user_settings({"last_directory": str(tmp_path)})
    assert json.loads(path.read_text(encoding="utf-8")) == {"last_directory": str(tmp_path)}
    assert list(path.parent.glob(".user_settings.*.tmp")) == []


def test_user_settings_reject_non_dict_input(tmp_path, monkeypatch):
    path = tmp_path / "user_settings.json"
    monkeypatch.setattr(config_loader, "USER_CONFIG_PATH", path)

    assert not config_loader.save_user_settings([])
    assert not path.exists()

def test_config_merge_rejects_invalid_nested_types():
    merged = config_loader._deep_merge(
        config_loader.DEFAULT_CONFIG,
        {
            "extensions": None,
            "monitoring": {"poll_interval_ms": "very fast"},
            "unknown_future_setting": {"enabled": True},
        },
    )

    assert merged["extensions"] == config_loader.DEFAULT_CONFIG["extensions"]
    assert merged["monitoring"]["poll_interval_ms"] == config_loader.DEFAULT_CONFIG["monitoring"]["poll_interval_ms"]
    assert merged["unknown_future_setting"] == {"enabled": True}


@pytest.mark.parametrize("moves", [
    [None],
    [["only-one-path"]],
    [["src", "dest", "extra"]],
    [[1, "dest"]],
    [["src", None]],
])
def test_undo_rejects_malformed_move_records_before_moving(tmp_path, moves):
    root = tmp_path
    destination = root / "Sorted" / "payload.txt"
    destination.parent.mkdir()
    destination.write_text("keep", encoding="utf-8")
    log = root / "sort_log.json"
    log.write_text(json.dumps({"moves": moves, "failed": []}), encoding="utf-8")

    assert undo.undo_sorting(str(root)) == (0, 1)
    assert destination.read_text(encoding="utf-8") == "keep"
    assert log.exists()


def test_undo_keeps_missing_source_and_destination_in_journal(tmp_path):
    root = tmp_path
    log = root / "sort_log.json"
    log.write_text(
        json.dumps({"moves": [["missing.txt", "Sorted/missing.txt"]], "failed": []}),
        encoding="utf-8",
    )

    assert undo.undo_sorting(str(root)) == (0, 1)
    assert log.exists()
    assert json.loads(log.read_text(encoding="utf-8"))["moves"] == [
        ["missing.txt", "Sorted/missing.txt"]
    ]


def test_undo_does_not_count_unmoved_planned_entry_as_restored(tmp_path):
    root = tmp_path
    source = root / "first.txt"
    destination = root / "Sorted" / "first.txt"
    destination.parent.mkdir()
    destination.write_text("moved", encoding="utf-8")
    second_source = root / "second.txt"
    second_source.write_text("not moved", encoding="utf-8")
    log = root / "sort_log.json"
    log.write_text(json.dumps({
        "moves": [
            ["first.txt", "Sorted/first.txt"],
            ["second.txt", "Sorted/second.txt"],
        ],
        "failed": [],
    }), encoding="utf-8")

    assert undo.undo_sorting(str(root)) == (1, 0)
    assert source.read_text(encoding="utf-8") == "moved"
    assert second_source.read_text(encoding="utf-8") == "not moved"
    assert not destination.exists()
    assert not log.exists()


def test_undo_batches_unmoved_planned_entries_into_one_compaction_write(
    tmp_path, monkeypatch
):
    root = tmp_path
    moves = []

    for index in range(250):
        name = f"not_moved_{index:04d}.txt"
        (root / name).write_text(f"source {index}", encoding="utf-8")
        moves.append([name, f"Docs/{name}"])

    # One genuinely missing entry keeps the journal available after recovery
    # and exercises the error-preservation path.
    moves.append(["missing.txt", "Docs/missing.txt"])
    log = root / "sort_log.json"
    log.write_text(json.dumps({"moves": moves, "failed": []}), encoding="utf-8")

    original_write = undo.write_sort_log
    writes = []

    def counted_write(*args, **kwargs):
        writes.append(args[0])
        return original_write(*args, **kwargs)

    monkeypatch.setattr(undo, "write_sort_log", counted_write)

    assert undo.undo_sorting(str(root)) == (0, 1)

    # One write records the missing-file error and one persists the compacted
    # journal, rather than rewriting it 250 times for untouched sources.
    assert len(writes) == 2
    saved = json.loads(log.read_text(encoding="utf-8"))
    assert saved["moves"] == [["missing.txt", "Docs/missing.txt"]]
    assert len(saved["failed"]) == 1

    for index in range(250):
        name = f"not_moved_{index:04d}.txt"
        assert (root / name).read_text(encoding="utf-8") == f"source {index}"


def test_undo_rechecks_symlink_after_initial_validation(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    internal = root / "internal"
    internal.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    outside_payload = outside / "payload.txt"
    outside_payload.write_text("must stay outside", encoding="utf-8")
    internal_payload = internal / "payload.txt"
    internal_payload.write_text("sorted copy", encoding="utf-8")
    link = root / "Sorted"
    try:
        link.symlink_to(internal, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")
    log = root / "sort_log.json"
    log.write_text(json.dumps({
        "moves": [["payload.txt", "Sorted/payload.txt"]],
        "failed": [],
    }), encoding="utf-8")

    real_resolve = undo._resolve_journal_path
    calls = 0

    def swap_after_initial_validation(base, relative):
        nonlocal calls
        calls += 1
        if calls == 3:
            link.unlink()
            link.symlink_to(outside, target_is_directory=True)
        return real_resolve(base, relative)

    monkeypatch.setattr(undo, "_resolve_journal_path", swap_after_initial_validation)

    assert undo.undo_sorting(str(root)) == (0, 1)
    assert outside_payload.read_text(encoding="utf-8") == "must stay outside"
    assert internal_payload.read_text(encoding="utf-8") == "sorted copy"
    assert log.exists()


def test_undo_filesystem_failure_preserves_destination_and_recovery_journal(
    tmp_path, monkeypatch
):
    root = tmp_path
    destination = root / "Sorted" / "payload.txt"
    destination.parent.mkdir()
    destination.write_text("recover me", encoding="utf-8")
    log = root / "sort_log.json"
    log.write_text(json.dumps({
        "moves": [["payload.txt", "Sorted/payload.txt"]],
        "failed": [],
    }), encoding="utf-8")

    def fail_move(_src, _dest):
        raise PermissionError("simulated filesystem denial")

    monkeypatch.setattr(undo, "move_file", fail_move)

    assert undo.undo_sorting(str(root)) == (0, 1)
    assert destination.read_text(encoding="utf-8") == "recover me"
    journal = json.loads(log.read_text(encoding="utf-8"))
    assert journal["moves"] == [["payload.txt", "Sorted/payload.txt"]]
    assert journal["failed"][0]["src"] == "payload.txt"
    assert "simulated filesystem denial" in journal["failed"][0]["error"]

def test_config_validation_sanitizes_invalid_nested_values(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({
        "extensions": {"Docs": "not-a-list", "Custom": [".custom", None]},
        "folder_aliases": {"Images_Web": [None, "Images"]},
        "name_patterns": {"Docs": ["invoice", 17]},
        "ai_classification": {"use_content_signatures": "false"},
        "monitoring": {"use_watchdog": 1, "poll_interval_ms": "very fast"},
        "dedup": {"sample_size_mb": 0, "hash_algorithm": "sha256"},
        "protect_projects": "false",
        "unknown_future_setting": {"enabled": True},
    }), encoding="utf-8")
    monkeypatch.setattr(config_loader, "CONFIG_PATH", str(path))
    monkeypatch.setattr(config_loader, "_config_cache", None)

    loaded = config_loader.get_config()

    assert loaded["extensions"]["Docs"] == config_loader.DEFAULT_CONFIG["extensions"]["Docs"]
    assert loaded["extensions"]["Custom"] == [".custom"]
    assert loaded["folder_aliases"]["Images_Web"] == config_loader.DEFAULT_CONFIG["folder_aliases"]["Images_Web"]
    assert loaded["name_patterns"]["Docs"] == config_loader.DEFAULT_CONFIG["name_patterns"]["Docs"]
    assert loaded["ai_classification"]["use_content_signatures"] is True
    assert loaded["monitoring"]["use_watchdog"] is False
    assert loaded["monitoring"]["poll_interval_ms"] == config_loader.DEFAULT_CONFIG["monitoring"]["poll_interval_ms"]
    assert loaded["dedup"]["sample_size_mb"] == config_loader.DEFAULT_CONFIG["dedup"]["sample_size_mb"]
    assert loaded["dedup"]["hash_algorithm"] == "blake2b"
    assert loaded["protect_projects"] is True
    assert loaded["unknown_future_setting"] == {"enabled": True}


def test_save_config_persists_validated_configuration(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config_loader, "CONFIG_PATH", str(path))
    monkeypatch.setattr(config_loader, "_config_cache", None)

    assert config_loader.save_config({
        "monitoring": {"poll_interval_ms": "fast"},
        "dedup": {"sample_size_mb": -1},
    })

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["monitoring"]["poll_interval_ms"] == config_loader.DEFAULT_CONFIG["monitoring"]["poll_interval_ms"]
    assert saved["dedup"]["sample_size_mb"] == config_loader.DEFAULT_CONFIG["dedup"]["sample_size_mb"]


def test_partial_legacy_config_keeps_new_defaults_and_unknown_keys(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({
            "extensions": {"Docs": [".txt"]},
            "monitoring": {"use_watchdog": True},
            "future_feature": {"enabled": True},
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(config_loader, "CONFIG_PATH", str(path))
    monkeypatch.setattr(config_loader, "_config_cache", None)

    loaded = config_loader.get_config()

    assert loaded["extensions"]["Docs"] == [".txt"]
    assert ".jpg" in loaded["extensions"]["Images_Web"]
    assert loaded["monitoring"]["use_watchdog"] is True
    assert loaded["monitoring"]["poll_interval_ms"] == 5000
    assert loaded["ai_classification"] == config_loader.DEFAULT_CONFIG["ai_classification"]
    assert loaded["future_feature"] == {"enabled": True}


def test_last_directory_ignores_non_string_legacy_value(tmp_path, monkeypatch):
    path = tmp_path / "user_settings.json"
    path.write_text(json.dumps({"last_directory": 123}), encoding="utf-8")
    monkeypatch.setattr(config_loader, "USER_CONFIG_PATH", path)

    assert config_loader.get_last_directory() == ""
