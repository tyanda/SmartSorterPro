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
