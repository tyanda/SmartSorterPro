import logging
import threading

import tkinter as tk

from gui.app import SmartSorterApp, TextHandler
from monitoring.poll_monitor import PollMonitor
from monitoring.watchdog_monitor import SortEventHandler


def test_window_close_waits_for_sorting_and_monitor_locks():
    class FakeApp:
        def __init__(self):
            self.sorting_lock = threading.Lock()
            self.poll_monitor = type("Monitor", (), {"_lock": threading.Lock()})()
            self.watchdog_monitor = type("Monitor", (), {"_lock": threading.Lock()})()
            self.callbacks = []
            self.destroyed = False

        def after(self, _delay, callback):
            self.callbacks.append(callback)

        def destroy(self):
            self.destroyed = True

        def _finish_close_when_idle(self):
            SmartSorterApp._finish_close_when_idle(self)

    app = FakeApp()
    app.sorting_lock.acquire()
    app.poll_monitor._lock.acquire()

    SmartSorterApp._finish_close_when_idle(app)

    assert not app.destroyed
    assert len(app.callbacks) == 1

    app.sorting_lock.release()
    app.poll_monitor._lock.release()
    app.callbacks.pop(0)()

    assert app.destroyed


def test_window_close_waits_for_watchdog_callback_lock():
    class FakeApp:
        def __init__(self):
            self.sorting_lock = threading.Lock()
            self.poll_monitor = type("Monitor", (), {"_lock": threading.Lock()})()
            self.watchdog_monitor = type("Monitor", (), {"_lock": threading.Lock()})()
            self.callbacks = []
            self.destroyed = False

        def after(self, _delay, callback):
            self.callbacks.append(callback)

        def destroy(self):
            self.destroyed = True

        def _finish_close_when_idle(self):
            SmartSorterApp._finish_close_when_idle(self)

    app = FakeApp()
    app.watchdog_monitor._lock.acquire()

    SmartSorterApp._finish_close_when_idle(app)

    assert not app.destroyed
    app.watchdog_monitor._lock.release()
    app.callbacks.pop(0)()
    assert app.destroyed


def test_text_handler_buffers_records_with_a_bounded_backlog():
    handler = TextHandler(max_records=3)

    for index in range(5):
        record = logging.LogRecord(
            "test", logging.INFO, __file__, index, f"message {index}", (), None
        )
        handler.emit(record)

    messages = handler.drain()

    assert messages[0].startswith("[WARNING]")
    assert "2" in messages[0]
    assert messages[1:] == ["message 2", "message 3", "message 4"]
    assert handler.drain() == []


def test_gui_progress_updates_are_coalesced_and_drained_on_ui_thread():
    from gui.services.ui_event_dispatcher import UIEventDispatcher

    class FakeLogHandler:
        def drain(self):
            return []

    class FakeShell:
        def __init__(self):
            self.progress = []

        def set_operation_progress(self, snapshot):
            self.progress.append(snapshot.progress)

    class FakeApp:
        def __init__(self):
            self._ui_pump_after_id = None
            self._closing = False
            self._active_operation_id = "op-1"
            self._ui_event_dispatcher = UIEventDispatcher()
            self.log_handler = FakeLogHandler()
            self.shell = FakeShell()
            self.scheduled = []

        def after(self, delay, callback):
            self.scheduled.append((delay, callback))
            return len(self.scheduled)

        def _dispatch_ui_events(self):
            return SmartSorterApp._dispatch_ui_events(self)

        def _drain_ui_updates(self):
            return SmartSorterApp._drain_ui_updates(self)

    app = FakeApp()
    SmartSorterApp._queue_progress_update(
        app, "op-1", 0.1, "Анализ", state="Scanning", cancellable=True
    )
    SmartSorterApp._queue_progress_update(
        app, "op-1", 0.5, "Анализ", state="Scanning", cancellable=True
    )
    SmartSorterApp._queue_progress_update(
        app, "op-1", 1.2, "Анализ завершён", state="Scanning", cancellable=False
    )

    SmartSorterApp._drain_ui_updates(app)

    assert app.shell.progress == [1.0]
    assert len(app.scheduled) == 1
    assert app.scheduled[0][0] == 50


def test_gui_ignores_progress_events_from_a_stale_operation():
    from gui.services.ui_event_dispatcher import (
        UIEvent,
        UIEventDispatcher,
        OperationProgress,
        UI_EVENT_OPERATION_PROGRESS,
    )

    class FakeShell:
        def __init__(self):
            self.progress = []

        def set_operation_progress(self, snapshot):
            self.progress.append(snapshot.progress)

    class FakeApp:
        _closing = False
        _active_operation_id = "current"
        shell = FakeShell()
        _ui_event_dispatcher = UIEventDispatcher()

    app = FakeApp()
    app._ui_event_dispatcher.publish(
        UIEvent(
            UI_EVENT_OPERATION_PROGRESS,
            (OperationProgress("stale", "Scanning", 0.9, None, None, "Old", True),),
        )
    )

    SmartSorterApp._dispatch_ui_events(app)

    assert app.shell.progress == []

def test_poll_monitor_does_not_start_callback_after_stop():
    calls = []
    monitor = PollMonitor(calls.append)
    monitor.stop()
    monitor._try_sort("C:/unused")

    assert calls == []


def test_watchdog_handler_does_not_start_callback_after_stop():
    calls = []
    handler = SortEventHandler(calls.append, threading.Lock())
    handler.stop()
    handler._try_sort("C:/unused/file.txt")

    assert calls == []

def test_gui_stats_report_real_counts_errors_and_speed():
    class FakeLabel:
        def __init__(self):
            self.text = ""

        def configure(self, *, text):
            self.text = text

    class FakeApp:
        def __init__(self):
            self.stats_labels = {
                name: FakeLabel()
                for name in ("files", "duplicates", "errors", "speed")
            }

    app = FakeApp()
    SmartSorterApp.update_stats(app, files=12, duplicates=3, errors=1, speed=4.5)

    assert app.stats_labels["files"].text == "12"
    assert app.stats_labels["duplicates"].text == "3"
    assert app.stats_labels["errors"].text == "1"
    assert app.stats_labels["speed"].text == "4.5 /с"


def test_watchdog_moved_event_rescans_watched_root_not_destination_folder(
    tmp_path, monkeypatch
):
    from types import SimpleNamespace
    import monitoring.watchdog_monitor as watchdog_module

    scheduled = []

    class FakeTimer:
        def __init__(self, _interval, callback, args=None):
            self.callback = callback
            self.args = args or []
            scheduled.append(self)

        def start(self):
            pass

        def cancel(self):
            pass

    monkeypatch.setattr(watchdog_module.threading, "Timer", FakeTimer)
    calls = []
    handler = SortEventHandler(calls.append, threading.Lock(), watch_path=str(tmp_path))
    destination = tmp_path / "Images_Web" / "photo.jpg"

    handler.on_moved(SimpleNamespace(is_directory=False, dest_path=str(destination)))

    assert len(scheduled) == 1
    scheduled[0].callback(*scheduled[0].args)
    handler.stop()

    assert calls == [str(tmp_path)]


def test_poll_monitor_skips_unchanged_folder_and_detects_new_file(tmp_path):
    calls = []
    monitor = PollMonitor(calls.append)
    with monitor._state_lock:
        monitor._is_monitoring = True

    monitor._try_sort(str(tmp_path))
    assert calls == [str(tmp_path)]

    monitor._try_sort(str(tmp_path))
    assert calls == [str(tmp_path)]

    (tmp_path / "new.txt").write_text("new", encoding="utf-8")
    monitor._try_sort(str(tmp_path))
    assert calls == [str(tmp_path), str(tmp_path)]
    monitor.stop()


def test_poll_monitor_periodically_rechecks_unchanged_folder(tmp_path):
    calls = []
    monitor = PollMonitor(calls.append)
    monitor._max_idle_cycles = 2
    with monitor._state_lock:
        monitor._is_monitoring = True

    monitor._try_sort(str(tmp_path))
    monitor._try_sort(str(tmp_path))
    assert len(calls) == 1
    monitor._try_sort(str(tmp_path))
    assert len(calls) == 2
    monitor.stop()


def test_gui_logging_handler_accepts_info_records():
    from gui.app import logger as app_logger

    class FakeTextbox:
        pass

    class FakeApp:
        textbox_logs = FakeTextbox()

    previous_level = app_logger.level
    app = FakeApp()
    SmartSorterApp._setup_logging(app)
    try:
        assert app_logger.level == logging.INFO
        assert app.log_handler.level == logging.INFO
    finally:
        app_logger.removeHandler(app.log_handler)
        app.log_handler.close()
        app_logger.setLevel(previous_level)


def test_close_drains_worker_completion_event_before_destroy():
    from gui.services.ui_event_dispatcher import UIEvent, UIEventDispatcher, UI_EVENT_SORTING_DONE

    class FakeApp:
        def __init__(self):
            self.sorting_lock = threading.Lock()
            self.sorting_lock.acquire()
            self.sorting_in_progress = True
            self.poll_monitor = type("Monitor", (), {"_lock": threading.Lock()})()
            self.watchdog_monitor = type("Monitor", (), {"_lock": threading.Lock()})()
            self._closing = True
            self._ui_event_dispatcher = UIEventDispatcher()
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_SORTING_DONE, (4, 0, 1, 0, False))
            )
            self.destroyed = False
            self.callbacks = []

        def _dispatch_ui_events(self, *, closing=False):
            SmartSorterApp._dispatch_ui_events(self, closing=closing)

        def _release_sort_lock(self):
            SmartSorterApp._release_sort_lock(self)

        def after(self, _delay, callback):
            self.callbacks.append(callback)

        def destroy(self):
            self.destroyed = True

    app = FakeApp()
    SmartSorterApp._finish_close_when_idle(app)

    assert not app.sorting_lock.locked()
    assert not app.sorting_in_progress
    assert app._ui_event_dispatcher.is_closed
    assert app.destroyed
    assert app.callbacks == []


def test_ui_event_dispatcher_routes_results_to_main_thread_handlers():
    from gui.services.ui_event_dispatcher import (
        UIEvent,
        UIEventDispatcher,
        UI_EVENT_SORTING_DONE,
        UI_EVENT_STATS,
        UI_EVENT_UNDO_DONE,
    )

    class FakeApp:
        def __init__(self):
            self._closing = False
            self._ui_event_dispatcher = UIEventDispatcher()
            self.calls = []
            self._ui_event_dispatcher.publish(UIEvent(UI_EVENT_STATS, (20, 2, 1, 5.5)))
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_SORTING_DONE, (18, 1, 0, 2, False))
            )
            self._ui_event_dispatcher.publish(UIEvent(UI_EVENT_UNDO_DONE, (18, 0)))

        def update_stats(self, *args):
            self.calls.append(("stats", args))

        def _sorting_done(self, *args):
            self.calls.append(("sorting_done", args))

        def _undo_done(self, *args):
            self.calls.append(("undo_done", args))

    app = FakeApp()
    SmartSorterApp._dispatch_ui_events(app)

    assert app.calls == [
        ("stats", (20, 2, 1, 5.5)),
        ("sorting_done", (18, 1, 0, 2, False)),
        ("undo_done", (18, 0)),
    ]



def test_folder_dialog_is_blocked_while_monitoring(monkeypatch):
    import gui.app as app_module

    class FakeApp:
        sorting_in_progress = False
        is_monitoring = True

    monkeypatch.setattr(
        app_module.filedialog,
        "askdirectory",
        lambda: (_ for _ in ()).throw(AssertionError("dialog must not open")),
    )

    SmartSorterApp.select_folder(FakeApp())


def test_drag_drop_is_blocked_while_sorting():
    class FakeApp:
        sorting_in_progress = True
        is_monitoring = False

    class Event:
        data = "{C:/new-workspace}"

    SmartSorterApp._on_drop(FakeApp(), Event())


def test_sort_confirmation_message_includes_current_analysis_counts():
    from gui.app import build_sort_confirmation_message

    message = build_sort_confirmation_message(
        "C:/workspace",
        {"moved": 12, "duplicates": 3, "skipped": 2, "errors": 1},
    )

    assert "C:/workspace" in message
    assert "К перемещению: 12" in message
    assert "Дубликаты: 3" in message
    assert "Пропущено: 2" in message
    assert "Ошибки: 1" in message
    assert "карантин" in message
    assert "могут отличаться" in message


def test_sort_confirmation_message_recommends_analysis_when_missing():
    from gui.app import build_sort_confirmation_message

    message = build_sort_confirmation_message("C:/workspace")

    assert "Анализ для этой папки не найден" in message
    assert "Начать сортировку?" in message


def test_manual_sort_requires_confirmation_before_acquiring_lock(tmp_path, monkeypatch):
    import gui.app as app_module

    class FakeApp:
        def __init__(self):
            self._last_analysis = None
            self.selected_path = str(tmp_path)
            self.lock_attempted = False

        def _validate_operation_path(self):
            return str(tmp_path)

        @property
        def last_analysis_for_selected_path(self):
            return None

        def _try_acquire_sort_lock(self):
            self.lock_attempted = True
            return False

    prompts = []
    monkeypatch.setattr(
        app_module.messagebox,
        "askyesno",
        lambda *args, **kwargs: prompts.append((args, kwargs)) or False,
    )
    app = FakeApp()

    SmartSorterApp.start_sorting_thread(app)

    assert len(prompts) == 1
    assert prompts[0][0][0] == "Подтверждение сортировки"
    assert app.lock_attempted is False


def test_manual_sort_refuses_to_start_when_recovery_journal_exists(tmp_path, monkeypatch):
    import gui.app as app_module

    (tmp_path / "sort_log.json").write_text(
        '{"moves": [], "failed": []}', encoding="utf-8"
    )

    class FakeApp:
        selected_path = str(tmp_path)
        lock_attempted = False

        def _validate_operation_path(self):
            return str(tmp_path)

        def _try_acquire_sort_lock(self):
            self.lock_attempted = True
            return False

    warnings = []
    prompts = []
    monkeypatch.setattr(
        app_module.messagebox,
        "showwarning",
        lambda *args, **kwargs: warnings.append((args, kwargs)),
    )
    monkeypatch.setattr(
        app_module.messagebox,
        "askyesno",
        lambda *args, **kwargs: prompts.append((args, kwargs)) or True,
    )
    app = FakeApp()

    SmartSorterApp.start_sorting_thread(app)

    assert len(warnings) == 1
    assert "не перезапишет журнал" in warnings[0][0][1]
    assert prompts == []
    assert app.lock_attempted is False


def test_last_analysis_is_available_only_for_the_folder_that_was_analyzed(tmp_path):
    class FakeApp:
        selected_path = str(tmp_path / "workspace")
        _last_analysis = {
            "path": str(tmp_path / "workspace"),
            "result": {"dry_run": True, "moved": 4},
        }

    app = FakeApp()
    assert SmartSorterApp.last_analysis_for_selected_path.fget(app) == {
        "dry_run": True, "moved": 4
    }

    app.selected_path = str(tmp_path / "another")
    assert SmartSorterApp.last_analysis_for_selected_path.fget(app) is None


def test_sorting_done_stores_only_successful_dry_run_for_its_folder(tmp_path):
    class FakeProgress:
        def stop(self):
            pass

        def set(self, _value):
            pass

    class FakeCancelEvent:
        def is_set(self):
            return False

    class FakeApp:
        def __init__(self):
            self.sorting_lock = threading.Lock()
            self.sorting_lock.acquire()
            self.sorting_in_progress = True
            self._closing = False
            self._active_operation_path = str(tmp_path)
            self._last_analysis = None
            self.cancel_event = FakeCancelEvent()
            self.progress_bar = FakeProgress()
            self.last_status_text = ""

        def _release_sort_lock(self):
            SmartSorterApp._release_sort_lock(self)

        def set_gui_state(self, _state):
            pass

    app = FakeApp()
    SmartSorterApp._sorting_done(app, 7, 0, 1, 2, True)

    assert app._last_analysis["path"] == str(tmp_path)
    assert app._last_analysis["result"]["moved"] == 7

    app = FakeApp()
    SmartSorterApp._sorting_done(app, 7, 1, 1, 2, True)
    assert app._last_analysis is None



def test_analysis_completion_stores_plan_for_matching_path_and_restores_controls(tmp_path):
    from core.sort_plan import PlanSummary, PreviewItem, SortPlan

    row = PreviewItem(
        str(tmp_path / "photo.jpg"),
        "photo.jpg",
        "Images_Web",
        str(tmp_path / "Images_Web" / "photo.jpg"),
        "File extension",
        "planned",
    )
    plan = SortPlan(
        str(tmp_path),
        (row,),
        PlanSummary.from_rows((row,)),
        "complete",
    )

    class FakeProgress:
        def __init__(self):
            self.stopped = False
            self.values = []

        def stop(self):
            self.stopped = True

        def set(self, value):
            self.values.append(value)

    class FakeShell:
        def __init__(self):
            self.states = []

        def set_operation_state(self, *args, **kwargs):
            self.states.append((args, kwargs))

    class FakeCancelEvent:
        def is_set(self):
            return False

    class FakeApp:
        def __init__(self):
            self.sorting_lock = threading.Lock()
            self.sorting_lock.acquire()
            self.sorting_in_progress = True
            self._closing = False
            self._active_operation_id = "op-1"
            self._active_operation_path = str(tmp_path)
            self._last_sort_plan = None
            self._last_analysis = None
            self.cancel_event = FakeCancelEvent()
            self.progress_bar = FakeProgress()
            self.shell = FakeShell()
            self.last_status_text = ""

        def _release_sort_lock(self):
            SmartSorterApp._release_sort_lock(self)

        def set_gui_state(self, state):
            self.gui_state = state

    app = FakeApp()
    SmartSorterApp._analysis_done(app, plan, "op-1")

    assert not app.sorting_lock.locked()
    assert app._last_sort_plan is plan
    assert app._last_analysis["path"] == str(tmp_path)
    assert app._last_analysis["result"]["planned"] == 1
    assert app.operation_state == "PreviewReady"
    assert app.gui_state == "normal"
    assert app.progress_bar.stopped
    assert app.progress_bar.values == [1.0]
    assert app.shell.states[-1][1]["progress"] == 1.0


def test_last_sort_plan_is_available_only_for_its_selected_folder(tmp_path):
    from core.sort_plan import PlanSummary, SortPlan

    plan = SortPlan(str(tmp_path / "one"), (), PlanSummary(), "complete")

    class FakeApp:
        selected_path = str(tmp_path / "one")
        _last_sort_plan = plan

    app = FakeApp()
    assert SmartSorterApp.last_sort_plan_for_selected_path.fget(app) is plan

    app.selected_path = str(tmp_path / "two")
    assert SmartSorterApp.last_sort_plan_for_selected_path.fget(app) is None


def test_analysis_completion_ignores_stale_operation_id(tmp_path):
    from core.sort_plan import PlanSummary, SortPlan

    class FakeLock:
        locked_state = True

        def locked(self):
            return self.locked_state

    class FakeApp:
        sorting_lock = FakeLock()
        sorting_in_progress = True
        _active_operation_id = "current"
        _closing = False
        _last_sort_plan = None
        _active_operation_path = str(tmp_path)

    app = FakeApp()
    plan = SortPlan(str(tmp_path), (), PlanSummary(), "complete")

    SmartSorterApp._analysis_done(app, plan, "stale")

    assert app.sorting_lock.locked()
    assert app._last_sort_plan is None



def test_late_progress_cannot_reenable_cancel_after_cancel_request():
    from gui.services.ui_event_dispatcher import (
        UIEvent,
        UIEventDispatcher,
        OperationProgress,
        UI_EVENT_OPERATION_PROGRESS,
    )

    class FakeCancelEvent:
        def is_set(self):
            return True

    class FakeShell:
        def __init__(self):
            self.progress = []

        def set_operation_progress(self, snapshot):
            self.progress.append(snapshot)

    class FakeApp:
        _closing = False
        _active_operation_id = "current"
        cancel_event = FakeCancelEvent()
        shell = FakeShell()
        _ui_event_dispatcher = UIEventDispatcher()

    app = FakeApp()
    app._ui_event_dispatcher.publish(
        UIEvent(
            UI_EVENT_OPERATION_PROGRESS,
            (OperationProgress("current", "Sorting", 0.6, None, None, "Сортировка", True),),
        )
    )

    SmartSorterApp._dispatch_ui_events(app)

    assert app.shell.progress == []



def test_shell_progress_applies_only_to_the_matching_operation_and_cancellable_state():
    from gui.services.ui_event_dispatcher import OperationProgress
    from gui.shell.application_shell import ApplicationShell

    class FakeLabel:
        def __init__(self):
            self.values = []

        def configure(self, **kwargs):
            self.values.append(kwargs)

    class FakeButton:
        def __init__(self):
            self.values = []

        def configure(self, **kwargs):
            self.values.append(kwargs)

    class FakeProgressBar:
        def __init__(self):
            self.values = []

        def set(self, value):
            self.values.append(value)

    shell = ApplicationShell.__new__(ApplicationShell)
    shell._operation_id = "op-current"
    shell._progress_mode = "determinate"
    shell.operation_label = FakeLabel()
    shell.cancel_button = FakeButton()
    shell.progress_bar = FakeProgressBar()

    snapshot = OperationProgress(
        "op-current", "Scanning", 0.65, 65, 100, "Анализ файлов", True
    )
    assert ApplicationShell.set_operation_progress(shell, snapshot)
    assert shell.operation_label.values[-1]["text"] == "Анализ файлов"
    assert shell.cancel_button.values[-1]["state"] == "normal"
    assert shell.progress_bar.values == [0.65]

    stale = OperationProgress(
        "op-old", "Scanning", 0.9, None, None, "Старый анализ", True
    )
    assert not ApplicationShell.set_operation_progress(shell, stale)
    assert shell.progress_bar.values == [0.65]



def test_shell_cancel_routes_to_existing_worker_cancel_event():
    class FakeCancelEvent:
        def __init__(self):
            self.cancelled = False

        def set(self):
            self.cancelled = True

        def is_set(self):
            return self.cancelled

    class FakeShell:
        def __init__(self):
            self.states = []

        def set_operation_state(self, *args, **kwargs):
            self.states.append((args, kwargs))

    class FakeApp:
        sorting_in_progress = True
        operation_state = "Scanning"
        last_status_text = ""
        _active_operation_id = "op-current"
        cancel_event = FakeCancelEvent()
        shell = FakeShell()

        def refresh_views(self):
            self.refreshed = True

    app = FakeApp()
    SmartSorterApp.cancel_sorting(app)

    assert app.cancel_event.is_set()
    assert app.operation_state == "Cancelling"
    assert app.shell.states[-1][0][1] == "Cancelling"
    assert app.shell.states[-1][1]["cancellable"] is False
    assert app.refreshed
