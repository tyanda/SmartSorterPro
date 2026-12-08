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


def test_text_handler_ignores_tcl_error_when_window_is_closing():
    class ClosedTextbox:
        def after(self, *_args):
            raise tk.TclError("application has been destroyed")

    handler = TextHandler(ClosedTextbox())
    record = logging.LogRecord("test", logging.INFO, __file__, 1, "closing", (), None)

    handler.emit(record)


def test_text_handler_ignores_destroyed_textbox():
    class DestroyedTextbox:
        def winfo_exists(self):
            raise tk.TclError("invalid command name")

    handler = TextHandler(DestroyedTextbox())
    handler.append_log("late log entry")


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

    assert app.stats_labels["files"].text == "📁 Файлов в папке: 12"
    assert app.stats_labels["duplicates"].text == "📦 Дубликатов: 3"
    assert app.stats_labels["errors"].text == "⚠ Ошибок: 1"
    assert app.stats_labels["speed"].text == "⚡ Скорость: 4.5 файлов/сек"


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

def test_gui_logging_displays_info_records(monkeypatch):
    from types import SimpleNamespace
    import gui.app as app_module

    displayed = []

    class FakeTextbox:
        def after(self, _delay, callback, *args):
            callback(*args)

        def winfo_exists(self):
            return True

        def configure(self, **_kwargs):
            pass

        def insert(self, _where, message):
            displayed.append(message)

        def index(self, _where):
            return "2.0"

        def see(self, _where):
            pass

    app = SimpleNamespace(textbox_logs=FakeTextbox())
    previous_level = app_module.logger.level

    try:
        SmartSorterApp._setup_logging(app)
        app_module.logger.info("analysis detail visible")
        assert any("analysis detail visible" in line for line in displayed)
    finally:
        app_module.logger.removeHandler(app.log_handler)
        app.log_handler.close()
        app_module.logger.setLevel(previous_level)

