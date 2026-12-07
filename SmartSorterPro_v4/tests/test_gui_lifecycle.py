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
