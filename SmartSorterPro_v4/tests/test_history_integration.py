from types import SimpleNamespace

from core.sort_plan import PlanSummary, PreviewItem, SortPlan
from gui.app import SmartSorterApp
from gui.services.ui_event_dispatcher import (
    UI_EVENT_ANALYSIS_DONE,
    UI_EVENT_SORTING_DONE,
    UI_EVENT_STATS,
    UI_EVENT_UNDO_DONE,
)


class FakeCancelEvent:
    def __init__(self, cancelled=False):
        self.cancelled = cancelled

    def is_set(self):
        return self.cancelled


class FakeDispatcher:
    def __init__(self):
        self.events = []

    def publish(self, event):
        self.events.append(event)
        return True


def _plan(path):
    row = PreviewItem(
        source_path=str(path / "photo.jpg"),
        source_name="photo.jpg",
        category="Images_Web",
        destination_path=str(path / "Images_Web" / "photo.jpg"),
        reason="Extension rule",
        outcome="planned",
    )
    return SortPlan(
        root_path=str(path),
        rows=(row,),
        summary=PlanSummary.from_rows((row,)),
        status="complete",
    )


def test_analysis_worker_appends_terminal_metadata_before_ui_completion(
    tmp_path, monkeypatch
):
    import gui.app as app_module

    captured = []
    monkeypatch.setattr(app_module, "append_operation_record", captured.append)
    plan = _plan(tmp_path)

    class FakeApp:
        cancel_event = FakeCancelEvent()
        _ui_event_dispatcher = FakeDispatcher()

        def _queue_progress_update(self, *_args, **_kwargs):
            return True

    monkeypatch.setattr(app_module, "build_sort_plan", lambda *_args, **_kwargs: plan)
    app = FakeApp()

    SmartSorterApp._run_analysis(app, str(tmp_path), "analysis-1")

    assert len(captured) == 1
    record = captured[0]
    assert record.operation_id == "analysis-1"
    assert record.operation_type == "analysis"
    assert record.trigger == "manual"
    assert record.status == "completed"
    assert record.planned == 1
    assert record.selected_folder == str(tmp_path)
    assert app._ui_event_dispatcher.events[-1].name == UI_EVENT_ANALYSIS_DONE


def test_manual_sort_worker_records_aggregate_result(tmp_path, monkeypatch):
    import gui.app as app_module

    captured = []
    monkeypatch.setattr(app_module, "append_operation_record", captured.append)
    monkeypatch.setattr(app_module, "sort_directory", lambda *_args, **_kwargs: (5, 1, 2, 1))

    class FakeApp:
        cancel_event = FakeCancelEvent()
        _ui_event_dispatcher = FakeDispatcher()

        def _queue_progress_update(self, *_args, **_kwargs):
            return True

    app = FakeApp()
    SmartSorterApp._run_sorting(app, str(tmp_path), False, "sort-1")

    assert len(captured) == 1
    record = captured[0]
    assert record.operation_id == "sort-1"
    assert record.operation_type == "sort"
    assert record.trigger == "manual"
    assert record.status == "partially_completed"
    assert record.moved == 5
    assert record.duplicates == 1
    assert record.skipped == 2
    assert record.errors == 1
    assert [event.name for event in app._ui_event_dispatcher.events] == [
        UI_EVENT_STATS,
        UI_EVENT_SORTING_DONE,
    ]


def test_undo_worker_records_restored_count_and_errors(tmp_path, monkeypatch):
    import gui.app as app_module

    captured = []
    monkeypatch.setattr(app_module, "append_operation_record", captured.append)
    monkeypatch.setattr(app_module, "undo_sorting", lambda _path: (3, 1))

    class FakeApp:
        _ui_event_dispatcher = FakeDispatcher()

    app = FakeApp()
    SmartSorterApp._run_undo(app, str(tmp_path), "undo-1")

    assert len(captured) == 1
    record = captured[0]
    assert record.operation_id == "undo-1"
    assert record.operation_type == "undo"
    assert record.trigger == "manual"
    assert record.status == "partially_completed"
    assert record.restored == 3
    assert record.errors == 1
    assert app._ui_event_dispatcher.events[-1].name == UI_EVENT_UNDO_DONE


def test_monitoring_worker_records_monitoring_trigger(tmp_path, monkeypatch):
    import gui.app as app_module

    captured = []
    monkeypatch.setattr(app_module, "append_operation_record", captured.append)
    monkeypatch.setattr(app_module, "sort_directory", lambda *_args, **_kwargs: (2, 0, 1, 0))

    class FakeApp:
        cancel_event = FakeCancelEvent()

    SmartSorterApp._auto_sort_callback(FakeApp(), str(tmp_path))

    assert len(captured) == 1
    record = captured[0]
    assert record.operation_type == "sort"
    assert record.trigger == "monitoring"
    assert record.status == "completed"
    assert record.moved == 2
    assert record.skipped == 1


def test_history_archive_write_failure_never_blocks_worker_completion(
    tmp_path, monkeypatch
):
    import gui.app as app_module

    def fail_append(_record):
        raise OSError("read-only archive")

    monkeypatch.setattr(app_module, "append_operation_record", fail_append)
    plan = _plan(tmp_path)

    class FakeApp:
        cancel_event = FakeCancelEvent()
        _ui_event_dispatcher = FakeDispatcher()

        def _queue_progress_update(self, *_args, **_kwargs):
            return True

    monkeypatch.setattr(app_module, "build_sort_plan", lambda *_args, **_kwargs: plan)
    app = FakeApp()

    SmartSorterApp._run_analysis(app, str(tmp_path), "analysis-fail-archive")

    assert app._ui_event_dispatcher.events[-1].name == UI_EVENT_ANALYSIS_DONE
