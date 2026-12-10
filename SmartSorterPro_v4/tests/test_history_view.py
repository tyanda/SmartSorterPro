from core.operation_history import HistoryRecord
from gui.views.history import (
    filter_history_records,
    history_record_summary,
    history_status_label,
)


def _record(operation_id, operation_type, status, folder, **counts):
    return HistoryRecord(
        schema_version=1,
        operation_id=operation_id,
        completed_at="2026-12-10T01:02:03+00:00",
        operation_type=operation_type,
        trigger="manual",
        selected_folder=folder,
        status=status,
        **counts,
    )


def test_history_filter_supports_operation_type_status_and_folder_search():
    records = (
        _record("a", "analysis", "completed", "C:/Music", planned=12),
        _record("b", "sort", "partially_completed", "C:/Photos", moved=8, errors=1),
        _record("c", "undo", "failed", "D:/Archive", restored=0, errors=1),
    )

    assert [r.operation_id for r in filter_history_records(records, operation_type="sort")] == ["b"]
    assert [r.operation_id for r in filter_history_records(records, status="failed")] == ["c"]
    assert [r.operation_id for r in filter_history_records(records, query="photos")] == ["b"]
    assert [r.operation_id for r in filter_history_records(records, query="monitoring")] == []


def test_history_filter_is_case_insensitive_and_preserves_newest_first_order():
    records = (
        _record("new", "sort", "completed", "C:/MUSIC", moved=4),
        _record("old", "analysis", "completed", "C:/music", planned=4),
    )

    assert [
        r.operation_id for r in filter_history_records(records, query="c:/music")
    ] == ["new", "old"]


def test_history_status_labels_are_explicit_and_localized():
    assert history_status_label("completed") == "Завершено"
    assert history_status_label("cancelled") == "Отменено"
    assert history_status_label("partially_completed") == "Частично"
    assert history_status_label("failed") == "Ошибка"


def test_history_record_summary_contains_only_aggregate_counts():
    item = _record(
        "sort-1",
        "sort",
        "completed",
        "C:/workspace",
        moved=10,
        duplicates=2,
        skipped=3,
        errors=0,
        duration_ms=1500,
    )

    summary = history_record_summary(item)

    assert "Перемещено: 10" in summary
    assert "Дубликаты: 2" in summary
    assert "Пропущено: 3" in summary
    assert "Ошибки: 0" in summary
    assert "1.5" in summary
