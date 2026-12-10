import os
from dataclasses import FrozenInstanceError
import threading

import pytest

from core import sorter
from core.sort_plan import build_sort_plan, PreviewItem


def _config(*, ai=False, protection=False):
    return {
        "extensions": {"Images_Web": [".jpg"], "Docs": [".txt"]},
        "folder_aliases": {},
        "date_sort_categories": [],
        "name_patterns": {"Docs": ["invoice"]},
        "dedup": {"sample_size_mb": 1},
        "ai_classification": {"enabled": ai},
        "protect_projects": protection,
    }


def _prepare(monkeypatch, config=None):
    monkeypatch.setattr(sorter, "get_config", lambda: config or _config())
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _path: False)


def _snapshot(root):
    result = {}
    for path in sorted(root.rglob("*")):
        relative = str(path.relative_to(root))
        if path.is_file() and not path.is_symlink():
            result[relative] = path.read_bytes()
        elif path.is_dir():
            result[relative + "/"] = None
        elif path.is_symlink():
            result[relative] = ("symlink", os.readlink(path))
    return result


def test_plan_models_are_immutable_and_summary_is_derived(tmp_path, monkeypatch):
    _prepare(monkeypatch)
    (tmp_path / "photo.jpg").write_bytes(b"photo")

    plan = build_sort_plan(str(tmp_path))

    assert plan.status == "complete"
    assert plan.summary.planned == 1
    assert plan.summary.moved == 1
    with pytest.raises(FrozenInstanceError):
        plan.rows[0].outcome = "skipped"
    with pytest.raises(FrozenInstanceError):
        plan.summary.planned = 99


def test_plan_only_includes_top_level_files_and_ignores_system_files(tmp_path, monkeypatch):
    _prepare(monkeypatch)
    (tmp_path / "photo.jpg").write_bytes(b"photo")
    (tmp_path / ".DS_Store").write_bytes(b"system")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "inside.jpg").write_bytes(b"nested")

    plan = build_sort_plan(str(tmp_path))

    assert [row.source_name for row in plan.rows] == ["photo.jpg"]
    assert plan.rows[0].destination_path == str(tmp_path / "Images_Web" / "photo.jpg")


def test_plan_reports_protected_project_directory(tmp_path, monkeypatch):
    _prepare(monkeypatch, _config(protection=True))
    project = tmp_path / "project"
    project.mkdir()
    (project / "pyproject.toml").write_text("[project]", encoding="utf-8")
    (project / "inside.jpg").write_bytes(b"keep")

    plan = build_sort_plan(str(project))

    assert plan.summary.skipped == 1
    assert plan.rows[0].outcome == "skipped"
    assert "Project Protection" in plan.rows[0].reason


def test_plan_reports_protected_child_project_without_entering_it(tmp_path, monkeypatch):
    _prepare(monkeypatch, _config(protection=True))
    (tmp_path / "outside.jpg").write_bytes(b"move")
    project = tmp_path / "project"
    project.mkdir()
    (project / "package.json").write_text("{}", encoding="utf-8")
    (project / "inside.jpg").write_bytes(b"keep")

    plan = build_sort_plan(str(tmp_path))

    assert plan.summary.planned == 1
    assert plan.summary.skipped == 1
    assert {row.source_name for row in plan.rows} == {"outside.jpg", "project"}


def test_plan_detects_duplicate_and_selects_quarantine_without_creating_it(
    tmp_path, monkeypatch
):
    _prepare(monkeypatch)
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"same")
    destination = tmp_path / "Images_Web" / "photo.jpg"
    destination.parent.mkdir()
    destination.write_bytes(b"same")
    monkeypatch.setattr(sorter, "are_files_duplicates", lambda *_args: True)

    plan = build_sort_plan(str(tmp_path))

    assert plan.summary.quarantined == 1
    assert plan.rows[0].outcome == "quarantine"
    assert plan.rows[0].is_duplicate
    assert plan.rows[0].destination_path == str(
        tmp_path / ".SmartSorterPro_Quarantine" / "photo.jpg"
    )
    assert not (tmp_path / ".SmartSorterPro_Quarantine").exists()


def test_plan_marks_unsafe_classifier_destination_as_error(tmp_path, monkeypatch):
    _prepare(monkeypatch, _config(ai=True))
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"photo")
    monkeypatch.setattr(
        sorter, "ai_classify",
        lambda *_args, **_kwargs: {"category": "../outside", "subfolder": None},
    )

    plan = build_sort_plan(str(tmp_path))

    assert plan.status == "partial"
    assert plan.summary.errors == 1
    assert plan.rows[0].outcome == "error"
    assert source.read_bytes() == b"photo"


def test_plan_reports_unsafe_conflict_rename_candidate(tmp_path, monkeypatch):
    _prepare(monkeypatch)
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"source")
    destination_dir = tmp_path / "Images_Web"
    destination_dir.mkdir()
    (destination_dir / "photo.jpg").write_bytes(b"existing")
    outside = tmp_path.parent / f"{tmp_path.name}_outside"
    outside.write_bytes(b"outside")
    link = destination_dir / "photo_1.jpg"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")
    monkeypatch.setattr(sorter, "are_files_duplicates", lambda *_args: False)

    plan = build_sort_plan(str(tmp_path))

    assert plan.status == "partial"
    assert plan.summary.errors == 1
    assert plan.rows[0].outcome == "error"
    assert source.read_bytes() == b"source"
    assert outside.read_bytes() == b"outside"

def test_plan_marks_locked_files_as_skipped(tmp_path, monkeypatch):
    _prepare(monkeypatch)
    source = tmp_path / "busy.txt"
    source.write_text("busy", encoding="utf-8")
    monkeypatch.setattr(sorter, "is_file_locked", lambda _path: True)

    plan = build_sort_plan(str(tmp_path))

    assert plan.summary.skipped == 1
    assert plan.rows[0].outcome == "skipped"
    assert plan.rows[0].reason == "File is locked or changing"


def test_cancelled_plan_is_explicit_and_never_partially_executed(tmp_path, monkeypatch):
    _prepare(monkeypatch, _config(ai=True))
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"photo")
    cancel = threading.Event()

    def classify_then_cancel(*_args, **_kwargs):
        cancel.set()
        return {"category": "Images_Web", "subfolder": None}

    monkeypatch.setattr(sorter, "ai_classify", classify_then_cancel)
    plan = build_sort_plan(str(tmp_path), cancel_flag=cancel)

    assert plan.status == "cancelled"
    assert "cancelled" in plan.errors[0].lower()
    assert source.read_bytes() == b"photo"
    assert not (tmp_path / "Images_Web").exists()
    assert not (tmp_path / "sort_log.json").exists()


def test_plan_does_not_change_any_filesystem_state(tmp_path, monkeypatch):
    _prepare(monkeypatch)
    (tmp_path / "photo.jpg").write_bytes(b"photo")
    (tmp_path / "invoice.txt").write_text("invoice", encoding="utf-8")
    before = _snapshot(tmp_path)

    build_sort_plan(str(tmp_path))

    assert _snapshot(tmp_path) == before
    assert not (tmp_path / "sort_log.json").exists()


def test_missing_folder_returns_failed_plan_with_error_row(tmp_path):
    missing = tmp_path / "missing"

    plan = build_sort_plan(str(missing))

    assert plan.status == "failed"
    assert plan.summary.errors == 1
    assert plan.rows[0].outcome == "error"


def test_symlink_root_is_skipped_without_touching_target(tmp_path, monkeypatch):
    _prepare(monkeypatch)
    target = tmp_path / "target"
    target.mkdir()
    (target / "photo.jpg").write_bytes(b"keep")
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(target, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")

    plan = build_sort_plan(str(alias))

    assert plan.summary.skipped == 1
    assert plan.rows[0].outcome == "skipped"
    assert (target / "photo.jpg").read_bytes() == b"keep"
    assert not (target / "Images_Web").exists()


def test_real_sort_consumes_plan_and_revalidates_source_snapshot(tmp_path, monkeypatch):
    from core import undo

    _prepare(monkeypatch)
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"original")
    real_write_log = undo.write_sort_log

    def publish_then_replace(log_path, log_data):
        real_write_log(log_path, log_data)
        source.write_bytes(b"replacement")

    # Simulate a source replacement after the recoverable journal is
    # published but immediately before the execution loop.
    monkeypatch.setattr(undo, "write_sort_log", publish_then_replace)
    result = sorter.sort_directory(str(tmp_path), silent=True)

    assert result[0] == 0
    assert result[1] >= 1
    assert source.read_bytes() == b"replacement"
    assert not (tmp_path / "Images_Web" / "photo.jpg").exists()
    assert (tmp_path / "sort_log.json").exists()
