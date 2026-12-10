import threading
import time

from gui.app import SmartSorterApp
from gui.services.ui_event_dispatcher import UIEventDispatcher
from monitoring.lifecycle import wait_for_monitor_quiescence
from monitoring.poll_monitor import PollMonitor
from monitoring.watchdog_monitor import SortEventHandler, WatchdogMonitor


def test_wait_for_monitor_quiescence_waits_for_active_callback():
    lock = threading.Lock()

    class FakeMonitor:
        _lock = lock
        is_monitoring = False

        @property
        def is_quiescent(self):
            return not self._lock.locked()

    monitor = FakeMonitor()
    monitor._lock.acquire()
    result = []
    worker = threading.Thread(
        target=lambda: result.append(wait_for_monitor_quiescence(monitor, timeout=1.0))
    )
    worker.start()
    time.sleep(0.03)
    assert worker.is_alive()
    monitor._lock.release()
    worker.join(timeout=1.0)

    assert not worker.is_alive()
    assert result == [True]


def test_wait_for_monitor_quiescence_times_out_without_releasing_foreign_lock():
    class FakeMonitor:
        def __init__(self):
            self._lock = threading.Lock()
            self._lock.acquire()

        @property
        def is_quiescent(self):
            return not self._lock.locked()

    monitor = FakeMonitor()
    assert wait_for_monitor_quiescence(monitor, timeout=0.01) is False
    assert monitor._lock.locked()
    monitor._lock.release()


def test_poll_stop_waits_for_inflight_callback_and_prevents_new_callbacks(tmp_path):
    started = threading.Event()
    release = threading.Event()
    calls = []

    def callback(path):
        calls.append(path)
        started.set()
        release.wait(timeout=2)

    monitor = PollMonitor(callback)
    with monitor._state_lock:
        monitor._is_monitoring = True

    worker = threading.Thread(target=monitor._try_sort, args=(str(tmp_path),))
    worker.start()
    assert started.wait(timeout=1)

    monitor.stop()
    assert wait_for_monitor_quiescence(monitor, timeout=0.02) is False
    release.set()
    worker.join(timeout=1)

    assert not worker.is_alive()
    assert wait_for_monitor_quiescence(monitor, timeout=1) is True
    monitor._try_sort(str(tmp_path))
    assert calls == [str(tmp_path)]


def test_watchdog_stop_retains_observer_until_thread_exits(tmp_path, monkeypatch):
    import monitoring.watchdog_monitor as watchdog_module

    class FakeObserver:
        def __init__(self):
            self.alive = False
            self.scheduled = None

        def schedule(self, handler, path, recursive=False):
            self.scheduled = (handler, path, recursive)

        def start(self):
            self.alive = True

        def stop(self):
            pass

        def join(self, timeout=None):
            pass

        def is_alive(self):
            return self.alive

    monkeypatch.setattr(watchdog_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(watchdog_module, "Observer", FakeObserver)
    monitor = WatchdogMonitor(lambda _path: None)
    monitor.start(str(tmp_path))

    assert monitor.is_monitoring
    assert monitor.stop(timeout=0) is False
    assert monitor._observer is not None
    assert not monitor.is_monitoring
    assert not monitor.is_quiescent

    monitor._observer.alive = False
    assert monitor.stop(timeout=0) is True
    assert monitor._observer is None
    assert monitor.is_quiescent


def test_monitor_transition_waits_until_old_callback_finishes_before_starting_new_mode():
    class FakeMonitor:
        def __init__(self, active=False):
            self._lock = threading.Lock()
            self._active = active
            self.stop_calls = 0

        @property
        def is_monitoring(self):
            return self._active

        @property
        def is_quiescent(self):
            return not self._active and not self._lock.locked()

        def stop(self):
            self.stop_calls += 1
            self._active = False

    class FakeApp:
        def __init__(self):
            self.poll_monitor = FakeMonitor(active=True)
            self.watchdog_monitor = FakeMonitor()
            self._monitor_state = "Running"
            self._active_monitor_mode = "Polling"
            self._requested_monitor_mode = "Polling"
            self._monitor_transition_id = 0
            self._monitor_transition_target = None
            self._monitor_transition_thread = None
            self._monitor_error = ""
            self._monitor_path = "C:/watch"
            self._monitor_mode = "Polling"
            self._use_watchdog = False
            self._closing = False
            self._ui_event_dispatcher = UIEventDispatcher()
            self.started_modes = []

        def refresh_views(self):
            pass

        def _stop_monitor_worker(self, *args):
            SmartSorterApp._stop_monitor_worker(self, *args)

        def _start_monitor(self, mode):
            self.started_modes.append(mode)
            self._active_monitor_mode = mode
            self._monitor_state = "Running"
            return True

        def _monitor_transition_done(self, *args):
            SmartSorterApp._monitor_transition_done(self, *args)

    app = FakeApp()
    app.poll_monitor._lock.acquire()
    worker = None
    try:
        assert SmartSorterApp._begin_monitor_transition(app, "Watchdog") is True
        worker = app._monitor_transition_thread
        assert app._monitor_state == "Stopping"
        assert app.started_modes == []
        assert worker.is_alive()
    finally:
        if app.poll_monitor._lock.locked():
            app.poll_monitor._lock.release()
    assert worker is not None
    worker.join(timeout=2)
    assert not worker.is_alive()

    SmartSorterApp._dispatch_ui_events(app)

    assert app.poll_monitor.stop_calls == 1
    assert app.started_modes == ["Watchdog"]
    assert app._active_monitor_mode == "Watchdog"
    assert app._monitor_state == "Running"


def test_failed_monitor_stop_never_starts_requested_replacement():
    class FakeMonitor:
        def __init__(self, active=False, quiescent=True):
            self._lock = threading.Lock()
            self._active = active
            self._quiescent_override = quiescent

        @property
        def is_monitoring(self):
            return self._active

        @property
        def is_quiescent(self):
            return self._quiescent_override and not self._lock.locked()

        def stop(self):
            self._active = False

    class FakeApp:
        def __init__(self):
            self.poll_monitor = FakeMonitor(active=True, quiescent=False)
            self.watchdog_monitor = FakeMonitor()
            self._monitor_state = "Running"
            self._active_monitor_mode = "Polling"
            self._requested_monitor_mode = "Watchdog"
            self._monitor_transition_id = 0
            self._monitor_transition_target = None
            self._monitor_transition_thread = None
            self._monitor_error = ""
            self._monitor_path = "C:/watch"
            self._monitor_mode = "Polling"
            self._use_watchdog = False
            self._closing = False
            self._ui_event_dispatcher = UIEventDispatcher()
            self.started_modes = []

        def refresh_views(self):
            pass

        def _stop_monitor_worker(self, *args):
            SmartSorterApp._stop_monitor_worker(self, *args)

        def _start_monitor(self, mode):
            self.started_modes.append(mode)
            return True

        def _monitor_transition_done(self, *args):
            SmartSorterApp._monitor_transition_done(self, *args)

    app = FakeApp()
    SmartSorterApp._begin_monitor_transition(app, "Watchdog")
    app._monitor_transition_thread.join(timeout=1)
    SmartSorterApp._dispatch_ui_events(app)

    assert app._monitor_state == "Failed"
    assert app.started_modes == []
    assert app._active_monitor_mode == "Polling"
    assert "не завершил callback" in app._monitor_error


def test_watchdog_unavailable_does_not_silently_fallback_to_polling(tmp_path, monkeypatch):
    import gui.app as app_module

    class FakePollMonitor:
        def __init__(self):
            self.start_calls = []

        @property
        def is_quiescent(self):
            return True

        @property
        def is_monitoring(self):
            return False

        def start(self, *_args):
            self.start_calls.append(_args)

    class FakeWatchdogMonitor:
        is_available = False
        is_monitoring = False
        is_quiescent = True

    class FakeApp:
        _closing = False
        sorting_in_progress = False
        _monitor_state = "Stopped"
        _monitor_error = ""
        _active_monitor_mode = None
        _monitor_path = ""
        _monitor_mode = ""
        _use_watchdog = False
        _requested_monitor_mode = "Watchdog"
        poll_monitor = FakePollMonitor()
        watchdog_monitor = FakeWatchdogMonitor()

        def refresh_views(self):
            pass

        def _validate_operation_path(self):
            return str(tmp_path)

        def get_config(self):
            return {"monitoring": {"poll_interval_ms": 5000}}

    errors = []
    monkeypatch.setattr(
        app_module.messagebox,
        "showerror",
        lambda *args, **kwargs: errors.append((args, kwargs)),
    )
    app = FakeApp()

    assert SmartSorterApp._start_monitor(app, "Watchdog") is False
    assert app.poll_monitor.start_calls == []
    assert app._monitor_state == "Failed"
    assert "Watchdog недоступен" in app._monitor_error
    assert errors


def test_set_monitor_mode_persists_choice_without_starting_monitor(monkeypatch):
    import gui.app as app_module

    class FakeApp:
        sorting_in_progress = False
        _monitor_state = "Stopped"
        _active_monitor_mode = None
        _requested_monitor_mode = "Polling"

        def __init__(self):
            self.config = {"monitoring": {"use_watchdog": False, "poll_interval_ms": 5000}}
            self.refreshed = False

        def get_config(self):
            return self.config

        def refresh_views(self):
            self.refreshed = True

    saved = []
    monkeypatch.setattr(app_module, "save_config", lambda config: saved.append(config) or True)
    monkeypatch.setattr(app_module, "reload_config", lambda: None)
    app = FakeApp()

    assert SmartSorterApp.set_monitor_mode(app, "Watchdog") is True
    assert saved[0]["monitoring"]["use_watchdog"] is True
    assert app._requested_monitor_mode == "Watchdog"
    assert app.refreshed


def test_window_close_waits_for_monitor_transition_worker():
    finished = threading.Event()

    class FakeMonitor:
        def __init__(self):
            self._lock = threading.Lock()

        @property
        def is_quiescent(self):
            return not self._lock.locked()

    class FakeApp:
        def __init__(self):
            self.sorting_lock = threading.Lock()
            self.poll_monitor = FakeMonitor()
            self.watchdog_monitor = FakeMonitor()
            self._monitor_transition_thread = threading.Thread(
                target=finished.wait, daemon=True
            )
            self._monitor_transition_thread.start()
            self._closing = True
            self._ui_event_dispatcher = UIEventDispatcher()
            self.callbacks = []
            self.destroyed = False

        def _dispatch_ui_events(self, *, closing=False):
            SmartSorterApp._dispatch_ui_events(self, closing=closing)

        def _finish_close_when_idle(self):
            SmartSorterApp._finish_close_when_idle(self)

        def after(self, _delay, callback):
            self.callbacks.append(callback)

        def destroy(self):
            self.destroyed = True

    app = FakeApp()
    try:
        SmartSorterApp._finish_close_when_idle(app)
        assert not app.destroyed
        assert len(app.callbacks) == 1
    finally:
        finished.set()
        app._monitor_transition_thread.join(timeout=1)

    assert not app._monitor_transition_thread.is_alive()
    app.callbacks.pop(0)()
    assert app.destroyed



def test_pending_watchdog_debounce_timer_is_cancelled_and_cannot_start_after_stop(
    tmp_path, monkeypatch
):
    import monitoring.watchdog_monitor as watchdog_module

    callbacks = []
    timers = []

    class FakeTimer:
        def __init__(self, _interval, callback, args):
            self.callback = callback
            self.args = args
            self.cancelled = False
            timers.append(self)

        def start(self):
            pass

        def cancel(self):
            self.cancelled = True

    monkeypatch.setattr(watchdog_module.threading, "Timer", FakeTimer)
    handler = SortEventHandler(
        lambda path: callbacks.append(path),
        threading.Lock(),
        watch_path=str(tmp_path),
    )
    source = str(tmp_path / "new-file.txt")
    handler._debounce_and_sort(source)

    assert len(timers) == 1
    handler.stop()
    assert timers[0].cancelled is True
    handler._try_sort(source)

    assert callbacks == []


def test_repeated_toggle_is_ignored_while_transition_is_in_progress():
    class FakeApp:
        _monitor_state = "Stopping"

        def __init__(self):
            self.started = 0
            self.stopped = 0

        def _start_monitor(self, _mode):
            self.started += 1

        def _begin_monitor_transition(self, _mode):
            self.stopped += 1

    app = FakeApp()
    SmartSorterApp.toggle_monitoring(app)

    assert app.started == 0
    assert app.stopped == 0


def test_selected_folder_cannot_change_while_monitor_is_active(monkeypatch):
    import gui.app as app_module

    class FakeApp:
        sorting_in_progress = False

        @property
        def is_monitoring(self):
            return True

    def unexpected_dialog(*_args, **_kwargs):
        raise AssertionError("Folder picker must not open while monitoring is active")

    monkeypatch.setattr(app_module.filedialog, "askdirectory", unexpected_dialog)
    SmartSorterApp.select_folder(FakeApp())


def test_polling_start_failure_is_reported_without_starting_watchdog(
    tmp_path, monkeypatch
):
    import gui.app as app_module

    class FakePollMonitor:
        start_calls = []

        @property
        def is_quiescent(self):
            return True

        @property
        def is_monitoring(self):
            return False

        def start(self, *args):
            self.start_calls.append(args)
            raise RuntimeError("polling worker could not start")

    class FakeWatchdogMonitor:
        is_available = True
        is_monitoring = False
        is_quiescent = True

        def __init__(self):
            self.start_calls = []

        def start(self, *args):
            self.start_calls.append(args)

    class FakeApp:
        _closing = False
        sorting_in_progress = False
        _monitor_state = "Stopped"
        _monitor_error = ""
        _active_monitor_mode = None
        _monitor_path = ""
        _monitor_mode = ""
        _use_watchdog = False
        _requested_monitor_mode = "Polling"

        def __init__(self):
            self.poll_monitor = FakePollMonitor()
            self.watchdog_monitor = FakeWatchdogMonitor()

        def refresh_views(self):
            pass

        def _validate_operation_path(self):
            return str(tmp_path)

        def get_config(self):
            return {"monitoring": {"poll_interval_ms": 5000}}

    errors = []
    monkeypatch.setattr(
        app_module.messagebox,
        "showerror",
        lambda *args, **kwargs: errors.append((args, kwargs)),
    )
    app = FakeApp()

    assert SmartSorterApp._start_monitor(app, "Polling") is False
    assert app._monitor_state == "Failed"
    assert "polling worker could not start" in app._monitor_error
    assert app.poll_monitor.start_calls
    assert app.watchdog_monitor.start_calls == []
    assert errors
