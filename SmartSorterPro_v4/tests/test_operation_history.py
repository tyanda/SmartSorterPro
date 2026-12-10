import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from core.operation_history import (
    HistoryArchiveReadError,
    HistoryRecord,
    append_operation_record,
    default_history_path,
    read_operation_history,
)


def record(
    operation_id="op-1",
    completed_at="2026-12-10T01:02:03+00:00",
    **overrides,
):
    values = {
        "schema_version": 1,
        "operation_id": operation_id,
        "completed_at": completed_at,
        "operation_type": "sort",
        "trigger": "manual",
        "selected_folder": "C:/workspace",
        "status": "completed",
        "moved": 4,
        "duplicates": 1,
        "skipped": 2,
        "errors": 0,
        "duration_ms": 1250,
    }
    values.update(overrides)
    return HistoryRecord(**values)


def test_default_history_path_uses_appdata(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))

    assert default_history_path() == str(
        tmp_path / "SmartSorterPro" / "operation_history.jsonl"
    )


def test_append_and_read_returns_newest_records_first(tmp_path):
    path = tmp_path / "operation_history.jsonl"
    older = record("older", "2026-12-09T23:59:00+00:00")
    newer = record("newer", "2026-12-10T01:00:00+00:00", moved=9)

    append_operation_record(older, path)
    append_operation_record(newer, path)

    assert read_operation_history(path) == [newer, older]


def test_serialized_record_contains_only_allowlisted_operation_metadata(tmp_path):
    path = tmp_path / "operation_history.jsonl"
    append_operation_record(record(), path)
    payload = json.loads(path.read_text(encoding="utf-8"))

    assert set(payload) == {
        "schema_version", "operation_id", "completed_at", "operation_type",
        "trigger", "selected_folder", "status", "moved", "duplicates",
        "skipped", "errors", "duration_ms",
    }
    serialized = json.dumps(payload).casefold()
    for forbidden in ("filename", "file_hash", "sha256", "file_content", "source_file"):
        assert forbidden not in serialized


def test_analysis_record_supports_planned_count_without_move_count():
    item = record(
        operation_type="analysis",
        planned=12,
        moved=None,
        duplicates=2,
        status="partially_completed",
    )

    payload = item.to_dict()

    assert payload["planned"] == 12
    assert "moved" not in payload


def test_reader_skips_malformed_and_truncated_lines_without_losing_valid_records(
    tmp_path, caplog
):
    path = tmp_path / "operation_history.jsonl"
    valid = record().to_dict()
    path.write_text(
        json.dumps(valid) + "\n{not-json}\n" + '{"schema_version":',
        encoding="utf-8",
    )

    records = read_operation_history(path)

    assert len(records) == 1
    assert records[0].operation_id == "op-1"
    assert "history record" in caplog.text.casefold()


def test_reader_skips_unknown_schema_records(tmp_path, caplog):
    path = tmp_path / "operation_history.jsonl"
    payload = record().to_dict()
    payload["schema_version"] = 99
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")

    assert read_operation_history(path) == []
    assert "schema" in caplog.text.casefold()


def test_missing_archive_is_an_empty_history(tmp_path):
    assert read_operation_history(tmp_path / "missing.jsonl") == []


def test_append_failure_is_contained_and_does_not_escape_to_caller(monkeypatch, caplog):
    def fail_open(*_args, **_kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr("core.operation_history.os.open", fail_open)

    append_operation_record(record())

    assert "append" in caplog.text.casefold() or "history" in caplog.text.casefold()


def test_archive_read_failure_is_reported_as_a_nonfatal_read_error(tmp_path, monkeypatch):
    path = tmp_path / "operation_history.jsonl"
    path.write_text("", encoding="utf-8")

    def fail_open(*_args, **_kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr("builtins.open", fail_open)

    with pytest.raises(HistoryArchiveReadError):
        read_operation_history(path)


def test_record_validation_rejects_negative_counts_and_unknown_states():
    with pytest.raises(ValueError):
        record(moved=-1)
    with pytest.raises(ValueError):
        record(status="maybe")
    with pytest.raises(ValueError):
        record(operation_type="delete")
    with pytest.raises(ValueError):
        record(trigger="background-unknown")


def test_record_requires_timezone_aware_iso_timestamp():
    with pytest.raises(ValueError):
        record(completed_at="2026-12-10T01:02:03")


def test_concurrent_appends_keep_every_complete_jsonl_record(tmp_path):
    path = tmp_path / "operation_history.jsonl"
    records = [
        record(
            f"op-{index}",
            f"2026-12-10T01:02:{index % 60:02d}+00:00",
            moved=index,
        )
        for index in range(80)
    ]

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda item: append_operation_record(item, path), records))

    loaded = read_operation_history(path)
    assert len(loaded) == 80
    assert {item.operation_id for item in loaded} == {
        item.operation_id for item in records
    }


def test_archive_does_not_apply_implicit_retention(tmp_path):
    path = tmp_path / "operation_history.jsonl"
    for index in range(5):
        append_operation_record(record(f"op-{index}"), path)

    assert len(read_operation_history(path)) == 5
    assert len(path.read_text(encoding="utf-8").splitlines()) == 5



def test_append_does_not_follow_archive_symlink(tmp_path):
    target = tmp_path / "outside.jsonl"
    target.write_text("untouched", encoding="utf-8")
    archive = tmp_path / "operation_history.jsonl"
    try:
        archive.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")

    append_operation_record(record(), archive)

    assert target.read_text(encoding="utf-8") == "untouched"


def test_reader_rejects_archive_symlink(tmp_path):
    target = tmp_path / "outside.jsonl"
    target.write_text(json.dumps(record().to_dict()) + "\n", encoding="utf-8")
    archive = tmp_path / "operation_history.jsonl"
    try:
        archive.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")

    with pytest.raises(HistoryArchiveReadError):
        read_operation_history(archive)
