import logging
import threading

import tkinter as tk

from gui.app import SmartSorterApp, TextHandler
from monitoring.poll_monitor import PollMonitor
from monitoring.watchdog_monitor import SortEventHandler


class _ShutdownHarness:
    """Minimal implementation of the shutdown contract used by headless tests."""

    SHUTDOWN_DEADLINE_SECONDS = SmartSorterApp.SHUTDOWN_DEADLINE_SECONDS

    def _shutdown_locks(self):
        return SmartSorterApp._shutdown_locks(self)

    def _log_shutdown_error(self, message):
        return SmartSorterApp._log_shutdown_error(self, message)

    def _finalize_shutdown(self):
        return SmartSorterApp._finalize_shutdown(self)

    def _schedule_close_poll(self, delay_ms=100):
        if getattr(self, "_close_poll_after_id", None) is not None:
            return
        self._close_poll_after_id = self.after(
            delay_ms, lambda: SmartSorterApp._finish_close_when_idle(self)
        )

def test_window_close_waits_for_sorting_and_monitor_locks():
    class FakeApp(_ShutdownHarness):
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
    class FakeApp(_ShutdownHarness):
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
    class FakeProgressBar:
        def __init__(self):
            self.values = []

        def set(self, value):
            self.values.append(value)

    class FakeLogHandler:
        def drain(self):
            return []

    class FakeApp(_ShutdownHarness):
        def __init__(self):
            self._progress_lock = threading.Lock()
            self._pending_progress = None
            self._ui_pump_after_id = None
            self._closing = False
            self.log_handler = FakeLogHandler()
            self.progress_bar = FakeProgressBar()
            self.scheduled = []

        def after(self, delay, callback):
            self.scheduled.append((delay, callback))
            return len(self.scheduled)

        def _dispatch_ui_events(self):
            self.dispatched_ui_events = True

        def _drain_ui_updates(self):
            return SmartSorterApp._drain_ui_updates(self)

    app = FakeApp()
    SmartSorterApp._queue_progress_update(app, 0.1)
    SmartSorterApp._queue_progress_update(app, 0.5)
    SmartSorterApp._queue_progress_update(app, 1.2)

    SmartSorterApp._drain_ui_updates(app)

    assert app.progress_bar.values == [1.0]
    assert app.dispatched_ui_events
    assert len(app.scheduled) == 1
    assert app.scheduled[0][0] == 50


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

    class FakeApp(_ShutdownHarness):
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


def test_gui_logging_handler_accepts_info_records(tmp_path, monkeypatch):
    from gui.app import logger as app_logger

    class FakeTextbox:
        pass

    class FakeApp(_ShutdownHarness):
        textbox_logs = FakeTextbox()

    previous_level = app_logger.level
    previous_handlers = list(app_logger.handlers)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    app = FakeApp()
    SmartSorterApp._setup_logging(app)
    try:
        assert app_logger.level == logging.INFO
        assert app.log_handler.level == logging.INFO
        assert app.file_log_handler is not None
        assert app.file_log_handler.baseFilename.startswith(str(tmp_path))
    finally:
        for handler in (app.log_handler, app.file_log_handler):
            if handler is not None:
                app_logger.removeHandler(handler)
                handler.close()
        app_logger.setLevel(previous_level)
        for handler in previous_handlers:
            if handler not in app_logger.handlers:
                app_logger.addHandler(handler)


def test_close_drains_worker_completion_event_before_destroy():
    from gui.services.ui_event_dispatcher import UIEvent, UIEventDispatcher, UI_EVENT_SORTING_DONE

    class FakeApp(_ShutdownHarness):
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

    class FakeApp(_ShutdownHarness):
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

    class FakeApp(_ShutdownHarness):
        sorting_in_progress = False
        is_monitoring = True

    monkeypatch.setattr(
        app_module.filedialog,
        "askdirectory",
        lambda: (_ for _ in ()).throw(AssertionError("dialog must not open")),
    )

    SmartSorterApp.select_folder(FakeApp())


def test_drag_drop_is_blocked_while_sorting():
    class FakeApp(_ShutdownHarness):
        sorting_in_progress = True
        is_monitoring = False

    class Event:
        data = "{C:/new-workspace}"

    SmartSorterApp._on_drop(FakeApp(), Event())


def test_shutdown_always_destroys_window_when_log_cleanup_fails(monkeypatch):
    import gui.app as app_module

    isolated_logger = logging.Logger("shutdown-test")
    isolated_logger.addHandler(logging.NullHandler())
    monkeypatch.setattr(app_module, "logger", isolated_logger)

    class ExplodingHandler:
        def __init__(self):
            self.closed = False
        def drain(self):
            raise RuntimeError("simulated drain failure")
        def close(self):
            self.closed = True
            raise RuntimeError("simulated GUI handler close failure")

    class ExplodingFileHandler:
        def __init__(self):
            self.closed = False
            self.flushed = False
        def flush(self):
            self.flushed = True
            raise OSError("simulated disk flush failure")
        def close(self):
            self.closed = True
            raise OSError("simulated file handler close failure")

    class ExplodingDispatcher:
        def __init__(self):
            self.closed = False
        def close(self):
            self.closed = True
            raise RuntimeError("simulated dispatcher close failure")

    class FakeApp(_ShutdownHarness):
        def __init__(self):
            self.current_monitor_event = None
            self._monitor_locks_guard = threading.Lock()
            self._retired_monitor_locks = []
            self.sorting_lock = threading.Lock()
            self.poll_monitor = None
            self.watchdog_monitor = None
            self.log_handler = ExplodingHandler()
            self.file_log_handler = ExplodingFileHandler()
            self._ui_event_dispatcher = ExplodingDispatcher()
            self.destroyed = False
        def _dispatch_ui_events(self, *, closing=False):
            pass
        def destroy(self):
            self.destroyed = True

    app = FakeApp()

    # Keep references because shutdown intentionally clears app attributes.
    gui_handler = app.log_handler
    file_handler = app.file_log_handler
    dispatcher = app._ui_event_dispatcher

    SmartSorterApp._finish_close_when_idle(app)

    assert gui_handler.closed
    assert file_handler.flushed
    assert file_handler.closed
    assert dispatcher.closed
    assert app.log_handler is None
    assert app.file_log_handler is None
    assert app.destroyed
