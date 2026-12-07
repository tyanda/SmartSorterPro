import os

import pytest

from core.path_utils import UnsafePathError, safe_join_under_root, validate_path_component
from core import sorter


@pytest.mark.parametrize(
    "component",
    [
        "", ".", "..", "../outside", r"..\\outside", r"C:\\outside",
        r"C:relative", r"\\server\\share", r"folder\\child",
        "folder/child", "name:stream", "CON", "con.txt", "LPT1.log",
        "trailing.", "trailing ", "bad\x00name",
    ],
)
def test_validate_path_component_rejects_unsafe_names(component):
    with pytest.raises(UnsafePathError):
        validate_path_component(component)


@pytest.mark.parametrize("component", ["Photos", "Документы", "Music_Projects", "report.v2"])
def test_validate_path_component_accepts_normal_names(component):
    assert validate_path_component(component) == component


def test_safe_join_under_root_returns_child_path(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    target = safe_join_under_root(root, "Photos", "2026-12")
    assert target == os.path.abspath(root / "Photos" / "2026-12")


def test_safe_join_under_root_rejects_symlink_to_outside(tmp_path):
    root = tmp_path / "workspace"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    link = root / "redirect"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")
    with pytest.raises(UnsafePathError):
        safe_join_under_root(root, "redirect", "payload.txt")


def _sort_config(folder_aliases=None, ai_enabled=False):
    return {
        "extensions": {"Images_Web": [".jpg"]},
        "folder_aliases": folder_aliases or {},
        "date_sort_categories": [],
        "name_patterns": {},
        "dedup": {},
        "ai_classification": {"enabled": ai_enabled},
        "protect_projects": False,
    }


def _prepare_sorter(monkeypatch, config):
    monkeypatch.setattr(sorter, "get_config", lambda: config)
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: [])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _path: False)


@pytest.mark.parametrize(
    "classification",
    [
        {"category": "../outside", "subfolder": None},
        {"category": r"C:\\outside", "subfolder": None},
        {"category": "Images_Web", "subfolder": "../../outside"},
        {"category": "Images_Web", "subfolder": r"C:\\outside"},
    ],
)
def test_sorter_rejects_unsafe_classifier_destination(tmp_path, monkeypatch, classification):
    root = tmp_path / "workspace"
    root.mkdir()
    source = root / "photo.jpg"
    source.write_bytes(b"photo")
    _prepare_sorter(monkeypatch, _sort_config(ai_enabled=True))
    monkeypatch.setattr(sorter, "ai_classify", lambda *_args, **_kwargs: classification)

    moved, errors, _skipped, _duplicates = sorter.sort_directory(str(root), silent=True)

    assert moved == 0
    assert errors == 1
    assert source.read_bytes() == b"photo"
    assert not (tmp_path / "outside").exists()


def test_sorter_ignores_traversal_alias_and_uses_category_folder(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    source = root / "photo.jpg"
    source.write_bytes(b"photo")
    _prepare_sorter(monkeypatch, _sort_config(folder_aliases={"Images_Web": ["../../outside"]}))

    moved, errors, _skipped, _duplicates = sorter.sort_directory(str(root), silent=True)

    assert (moved, errors) == (1, 0)
    assert (root / "Images_Web" / "photo.jpg").read_bytes() == b"photo"
    assert not (tmp_path / "outside").exists()


def test_sorter_ignores_alias_symlink_to_outside(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    source = root / "photo.jpg"
    source.write_bytes(b"photo")
    link = root / "External"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")
    _prepare_sorter(monkeypatch, _sort_config(folder_aliases={"Images_Web": ["External"]}))

    moved, errors, _skipped, _duplicates = sorter.sort_directory(str(root), silent=True)

    assert (moved, errors) == (1, 0)
    assert (root / "Images_Web" / "photo.jpg").read_bytes() == b"photo"
    assert list(outside.iterdir()) == []


def test_sorter_rejects_category_directory_symlink_to_outside(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    source = root / "photo.jpg"
    source.write_bytes(b"photo")
    link = root / "Images_Web"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")
    _prepare_sorter(monkeypatch, _sort_config())

    moved, errors, _skipped, _duplicates = sorter.sort_directory(str(root), silent=True)

    assert moved == 0
    assert errors == 1
    assert source.read_bytes() == b"photo"
    assert list(outside.iterdir()) == []
