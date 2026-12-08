import json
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


@pytest.mark.parametrize(
    "source_path,destination_path",
    [
        ("../outside.txt", "Sorted/outside.txt"),
        ("..\\\\outside.txt", "Sorted/outside.txt"),
        ("C:\\\\outside.txt", "Sorted/outside.txt"),
        ("nested/important.txt", "Sorted/important.txt"),
        ("sort_log.json", "Sorted/sort_log.json"),
        ("file.txt", "sort_log.json"),
        ("file.txt", "../outside.txt"),
        ("file.txt", "Sorted/../outside.txt"),
        ("file.txt", "outside.txt"),
    ],
)
def test_undo_rejects_untrusted_journal_paths_before_moving_anything(
    tmp_path, source_path, destination_path
):
    from core import undo

    source = tmp_path / "file.txt"
    source.write_text("keep", encoding="utf-8")
    outside = tmp_path.parent / "outside.txt"
    outside.write_text("outside sentinel", encoding="utf-8")
    log_path = tmp_path / "sort_log.json"
    log_path.write_text(
        json.dumps({"moves": [[source_path, destination_path]], "failed": []}),
        encoding="utf-8",
    )

    assert undo.undo_sorting(str(tmp_path)) == (0, 1)
    assert source.read_text(encoding="utf-8") == "keep"
    assert outside.read_text(encoding="utf-8") == "outside sentinel"
    assert log_path.exists()


def test_undo_rejects_destination_symlink_to_outside(tmp_path):
    import json
    from core import undo

    outside = tmp_path.parent / "outside"
    outside.mkdir()
    sentinel = outside / "payload.txt"
    sentinel.write_text("outside sentinel", encoding="utf-8")
    root = tmp_path / "workspace"
    root.mkdir()
    link = root / "Sorted"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")
    log_path = root / "sort_log.json"
    log_path.write_text(
        json.dumps({"moves": [["file.txt", "Sorted/payload.txt"]], "failed": []}),
        encoding="utf-8",
    )

    assert undo.undo_sorting(str(root)) == (0, 1)
    assert sentinel.read_text(encoding="utf-8") == "outside sentinel"
    assert log_path.exists()


def test_sorter_skips_source_symlink_to_external_file(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside.jpg"
    outside.write_bytes(b"do not move")
    link = root / "linked.jpg"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")
    _prepare_sorter(monkeypatch, _sort_config())

    result = sorter.sort_directory(str(root), silent=True)

    assert result == (0, 0, 0, 0)
    assert link.is_symlink()
    assert outside.read_bytes() == b"do not move"
    assert not (root / "Images_Web").exists()


def test_sorter_rejects_symlink_as_selected_root(tmp_path, monkeypatch):
    real_root = tmp_path / "real"
    real_root.mkdir()
    source = real_root / "photo.jpg"
    source.write_bytes(b"keep")
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(real_root, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")
    _prepare_sorter(monkeypatch, _sort_config())

    result = sorter.sort_directory(str(alias), silent=True)

    assert result == (0, 0, 1, 0)
    assert source.read_bytes() == b"keep"
    assert not (real_root / "Images_Web").exists()


def test_move_file_rejects_symlink_source(tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    link = tmp_path / "source.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")

    with pytest.raises(OSError, match="symlink/reparse point"):
        sorter.move_file(str(link), str(tmp_path / "destination.txt"))

    assert outside.read_text(encoding="utf-8") == "outside"
    assert link.is_symlink()


def test_move_file_does_not_follow_source_swapped_to_symlink(tmp_path, monkeypatch):
    source = tmp_path / "source.txt"
    destination = tmp_path / "destination.txt"
    outside = tmp_path / "outside.txt"
    source.write_text("original", encoding="utf-8")
    outside.write_text("external", encoding="utf-8")
    probe = tmp_path / "symlink-probe"
    try:
        probe.symlink_to(outside)
        probe.unlink()
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")

    original_link = sorter.os.link

    def swap_source_then_link(src, dest, **kwargs):
        os.unlink(src)
        os.symlink(outside, src)
        return original_link(src, dest, **kwargs)

    monkeypatch.setattr(sorter.os, "link", swap_source_then_link)

    with pytest.raises(OSError):
        sorter.move_file(str(source), str(destination))

    assert source.is_symlink()
    assert outside.read_text(encoding="utf-8") == "external"
    assert not os.path.lexists(destination)
