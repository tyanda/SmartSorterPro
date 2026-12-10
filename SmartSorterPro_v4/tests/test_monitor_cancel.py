import logging
import threading
from contextlib import contextmanager

from gui.app import SmartSorterApp
from gui.services.ui_event_dispatcher import UIEventDispatcher
from monitoring.poll_monitor import PollMonitor
from monitoring.watchdog_monitor import WatchdogMonitor, WATCHDOG_AVAILABLE


class MonitorHarness:
    """Headless harness that exercises the application's real lifecycle methods."""
    SHUTDOWN_DEADLINE_SECONDS = SmartSorterApp.SHUTDOWN_DEADLINE_SECONDS

    def __init__(self, path):
        self.path = str(path)
        self.cancel_event = threading.Event()
        self.current_monitor_event = None
        self._retired_monitor_locks = []
        self._pending_watchdog_stops = []
        self._watchdog_stop_locks = []
        self._monitor_locks_guard = threading.Lock()
        self._closing = False
        self._close_poll_after_id = None
        self._close_started_at = None
        self._close_warning_shown = False
        self.shutdown_timeout_calls = []
        self.sorting_in_progress = False
        self.sorting_lock = threading.Lock()
        self.operation_state = "Idle"
        # Mirror the app property used by the manual-sort confirmation path.
        self.last_analysis_for_selected_path = None
        self._monitor_path = ""
        self._monitor_mode = ""
        self._use_watchdog = False
        self.poll_monitor = None
        self.watchdog_monitor = None
        self.config = {
            "monitoring": {"use_watchdog": False, "poll_interval_ms": 5000}
        }
        self.scheduled = []
        self.cancelled_jobs = []
        self.destroyed = False
        self.controls_state = "normal"
        self._progress_lock = threading.Lock()
        self._pending_progress = None
        self._ui_event_dispatcher = UIEventDispatcher()
        self.progress_bar = type(
            "ProgressBar",
            (),
            {
                "stop": lambda _self: None,
                "configure": lambda _self, **_kwargs: None,
                "set": lambda _self, _value: None,
            },
        )()
        self.worker = None

    @property
    def is_monitoring(self):
        return SmartSorterApp.is_monitoring.fget(self)

    def _validate_operation_path(self):
        return self.path

    def get_config(self):
        return self.config

    def after(self, delay, callback):
        self.scheduled.append((delay, callback))
        return len(self.scheduled)

    def _schedule_close_poll(self, delay_ms=100):
        return SmartSorterApp._schedule_close_poll(self, delay_ms)

    def _run_close_poll(self):
        return SmartSorterApp._run_close_poll(self)

    def _retry_pending_watchdog_stops(self):
        return SmartSorterApp._retry_pending_watchdog_stops(self)

    def refresh_views(self):
        pass

    def _remember_monitor_lock(self, monitor):
        return SmartSorterApp._remember_monitor_lock(self, monitor)

    def _prune_retired_monitor_locks(self):
        return SmartSorterApp._prune_retired_monitor_locks(self)

    def _start_watchdog_finalizer(self, monitor):
        return SmartSorterApp._start_watchdog_finalizer(self, monitor)

    def _launch_watchdog_finalizer(self, monitor, stop_lock):
        return SmartSorterApp._launch_watchdog_finalizer(self, monitor, stop_lock)

    def _stop_monitoring(self):
        return SmartSorterApp._stop_monitoring(self)

    def _auto_sort_callback(self, path, cancel_event):
        return SmartSorterApp._auto_sort_callback(self, path, cancel_event)

    def _try_acquire_sort_lock(self):
        return SmartSorterApp._try_acquire_sort_lock(self)

    def _release_sort_lock(self):
        return SmartSorterApp._release_sort_lock(self)

    def set_gui_state(self, state):
        return SmartSorterApp.set_gui_state(self, state)

    def _run_sorting(self, path, dry_run):
        return SmartSorterApp._run_sorting(self, path, dry_run)

    def _queue_progress_update(self, value):
        return SmartSorterApp._queue_progress_update(self, value)

    def _start_worker(self, target, args):
        self.worker = threading.Thread(target=target, args=args, daemon=False)
        self.worker.start()
        return True

    def after_cancel(self, job):
        self.cancelled_jobs.append(job)

    def _dispatch_ui_events(self, *, closing=False):
        return SmartSorterApp._dispatch_ui_events(self, closing=closing)

    def _shutdown_locks(self):
        return SmartSorterApp._shutdown_locks(self)

    def _log_shutdown_error(self, message):
        return SmartSorterApp._log_shutdown_error(self, message)

    def _finalize_shutdown(self):
        return SmartSorterApp._finalize_shutdown(self)

    def _show_shutdown_timeout(self, *, force_allowed):
        # Mirror the real dialog's idempotence: repeated polls keep one prompt,
        # while a changed safety state replaces it with updated choices.
        if (
            getattr(self, "_shutdown_prompt", None) is not None
            and getattr(self, "_shutdown_force_allowed", None) == force_allowed
        ):
            return
        self._shutdown_force_allowed = force_allowed
        self._shutdown_prompt = object()
        self.shutdown_timeout_calls.append(force_allowed)

    def _finish_close_when_idle(self):
        return SmartSorterApp._finish_close_when_idle(self)

    def destroy(self):
        self.destroyed = True


def _start(app):
    SmartSorterApp.toggle_monitoring(app)
    assert app.is_monitoring
    assert app.current_monitor_event is not None
    return app.poll_monitor


def _stop(app):
    SmartSorterApp.toggle_monitoring(app)
    assert not app.is_monitoring


def test_manual_cancel_event_is_independent_of_monitor_generation(tmp_path):
    app = MonitorHarness(tmp_path)
    app.sorting_in_progress = True
    app.operation_state = "Sorting"

    SmartSorterApp.cancel_sorting(app)

    assert app.cancel_event.is_set()
    assert app.current_monitor_event is None


def test_cancelled_manual_operation_does_not_cancel_auto_sort(monkeypatch, tmp_path):
    import gui.app as app_module

    app = MonitorHarness(tmp_path)
    manual_entered = threading.Event()
    manual_cancelled = threading.Event()
    auto_events = []

    def controlled_sort(_path, **kwargs):
        cancel_flag = kwargs["cancel_flag"]
        if cancel_flag is app.cancel_event:
            manual_entered.set()
            if cancel_flag.wait(2):
                manual_cancelled.set()
        else:
            auto_events.append(cancel_flag)
        return 0, 0, 0, 0

    monkeypatch.setattr(app_module, "save_last_directory", lambda _path: None)
    monkeypatch.setattr(app_module.messagebox, "askyesno", lambda *args, **kwargs: True)
    monkeypatch.setattr(app_module, "sort_directory", controlled_sort)
    monkeypatch.setattr(PollMonitor, "_run_loop", lambda self: None)

    # Exercise the real manual-operation start and cancellation methods.
    SmartSorterApp.start_sorting_thread(app)
    assert manual_entered.wait(2)
    SmartSorterApp.cancel_sorting(app)
    app.worker.join(2)

    assert not app.worker.is_alive()
    assert manual_cancelled.is_set()
    assert app.cancel_event.is_set()

    # The manual worker has completed; release its UI-owned operation lock.
    SmartSorterApp._release_sort_lock(app)
    monitor = _start(app)
    monitor._sort_callback(app.path)

    assert len(auto_events) == 1
    assert auto_events[0] is app.current_monitor_event
    assert auto_events[0] is not app.cancel_event
    assert not auto_events[0].is_set()

    _stop(app)



def test_watchdog_generation_uses_its_own_cancellation_event(monkeypatch, tmp_path):
    import gui.app as app_module

    class FakeWatchdogMonitor:
        def __init__(self, callback):
            self._sort_callback = callback
            self._lock = threading.Lock()
            self.is_monitoring = False
            self.is_available = True

        def start(self, _path):
            self.is_monitoring = True

        def request_stop(self):
            self.is_monitoring = False

        def stop(self, *, wait=True):
            self.is_monitoring = False

    app = MonitorHarness(tmp_path)
    app.config["monitoring"]["use_watchdog"] = True
    monkeypatch.setattr(app_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(app_module, "WatchdogMonitor", FakeWatchdogMonitor)

    received = []
    monkeypatch.setattr(
        app_module,
        "sort_directory",
        lambda *args, **kwargs: received.append(kwargs["cancel_flag"]),
    )

    SmartSorterApp.toggle_monitoring(app)
    event = app.current_monitor_event
    assert app.watchdog_monitor.is_monitoring
    assert app.poll_monitor is None

    app.watchdog_monitor._sort_callback(app.path)

    assert received == [event]
    assert not event.is_set()

    _stop(app)
    assert event.is_set()

def test_watchdog_stop_is_async_and_shutdown_waits_for_it(monkeypatch, tmp_path):
    import gui.app as app_module

    stop_entered = threading.Event()
    release_stop = threading.Event()
    stop_finished = threading.Event()

    class SlowWatchdogMonitor:
        def __init__(self, callback):
            self._sort_callback = callback
            self._lock = threading.Lock()
            self.is_monitoring = False
            self.is_available = True

        def start(self, _path):
            self.is_monitoring = True

        def request_stop(self):
            self.is_monitoring = False

        def stop(self, *, wait=True):
            stop_entered.set()
            assert release_stop.wait(2)
            self.is_monitoring = False
            stop_finished.set()

    app = MonitorHarness(tmp_path)
    app.config["monitoring"]["use_watchdog"] = True
    app._ui_pump_after_id = None
    app.log_handler = None
    monkeypatch.setattr(app_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(app_module, "WatchdogMonitor", SlowWatchdogMonitor)

    SmartSorterApp.toggle_monitoring(app)
    event = app.current_monitor_event
    monitor = app.watchdog_monitor

    # Stop returns to the caller while the deliberately blocked observer stop
    # runs in a worker, rather than freezing the Tk/main thread.
    SmartSorterApp.toggle_monitoring(app)
    assert event.is_set()
    assert app.watchdog_monitor is None
    assert stop_entered.wait(1)

    stop_lock = next(
        lock for lock in app._retired_monitor_locks if lock is not monitor._lock
    )
    assert stop_lock.locked()

    SmartSorterApp._on_close(app)
    assert not app.destroyed
    assert len(app.scheduled) == 1

    release_stop.set()
    assert stop_finished.wait(2)
    assert stop_lock.acquire(timeout=2)
    stop_lock.release()

    _delay, retry = app.scheduled.pop(0)
    retry()
    assert app.destroyed


def test_stopping_monitor_cancels_in_flight_auto_sort(monkeypatch, tmp_path):
    import gui.app as app_module

    app = MonitorHarness(tmp_path)
    monkeypatch.setattr(PollMonitor, "_run_loop", lambda self: None)
    monkeypatch.setattr(PollMonitor, "_snapshot", staticmethod(lambda _path: ()))

    entered = threading.Event()
    cancelled = threading.Event()

    def blocked_sort(*_args, **kwargs):
        entered.set()
        if kwargs["cancel_flag"].wait(2):
            cancelled.set()

    monkeypatch.setattr(app_module, "sort_directory", blocked_sort)
    monitor = _start(app)
    run_event = app.current_monitor_event

    worker = threading.Thread(target=monitor._try_sort, args=(app.path,))
    worker.start()
    assert entered.wait(2)

    _stop(app)
    worker.join(2)

    assert not worker.is_alive()
    assert run_event.is_set()
    assert cancelled.is_set()
    assert not monitor._lock.locked()


def test_restart_uses_new_event_and_retains_busy_old_generation_lock(
    monkeypatch, tmp_path
):
    app = MonitorHarness(tmp_path)
    monkeypatch.setattr(PollMonitor, "_run_loop", lambda self: None)

    first_monitor = _start(app)
    event_1 = app.current_monitor_event
    lock_1 = first_monitor._lock
    lock_1.acquire()

    _stop(app)
    second_monitor = _start(app)
    event_2 = app.current_monitor_event
    lock_2 = second_monitor._lock

    assert event_1.is_set()
    assert not event_2.is_set()
    assert event_1 is not event_2
    assert lock_1 in app._retired_monitor_locks
    assert lock_2 in app._retired_monitor_locks

    lock_1.release()
    _stop(app)


def test_shutdown_waits_for_locks_from_retired_monitor_generations(
    monkeypatch, tmp_path
):
    app = MonitorHarness(tmp_path)
    app._ui_pump_after_id = None
    app.log_handler = None
    monkeypatch.setattr(PollMonitor, "_run_loop", lambda self: None)

    first_monitor = _start(app)
    lock_1 = first_monitor._lock
    lock_1.acquire()
    _stop(app)

    second_monitor = _start(app)
    event_2 = app.current_monitor_event
    lock_2 = second_monitor._lock

    SmartSorterApp._on_close(app)

    assert app._closing
    assert app.cancel_event.is_set()
    assert event_2.is_set()
    assert not app.destroyed
    assert len(app.scheduled) == 1
    assert lock_1 in app._retired_monitor_locks
    assert lock_2 not in app._retired_monitor_locks

    lock_1.release()
    _delay, retry = app.scheduled.pop(0)
    retry()

    assert app.destroyed


def test_fast_stop_start_uses_distinct_events_across_real_worker_threads(
    monkeypatch, tmp_path
):
    import gui.app as app_module
    from core import sorter
    import core.operation_lock as operation_lock

    app = MonitorHarness(tmp_path)
    monkeypatch.setattr(PollMonitor, "_run_loop", lambda self: None)
    monkeypatch.setattr(PollMonitor, "_snapshot", staticmethod(lambda _path: ()))

    old_started = threading.Event()
    old_cancelled = threading.Event()
    old_finished = threading.Event()
    allow_old_finish = threading.Event()
    new_attempted = threading.Event()
    new_lock_confirmed_busy = threading.Event()
    new_started = threading.Event()

    calls = []
    calls_lock = threading.Lock()
    order = []
    order_lock = threading.Lock()
    def record_order(value):
        with order_lock:
            order.append(value)
    worker_errors = []
    second_event = None
    real_sort_directory = app_module.sort_directory
    real_lock = operation_lock._FILESYSTEM_OPERATION_LOCK

    class ObservedFilesystemLock:
        def __enter__(self):
            if threading.current_thread().name == "new-monitor-generation":
                # A non-blocking probe proves the old generation still owns
                # the actual process-wide lock before this thread blocks.
                if real_lock.acquire(blocking=False):
                    real_lock.release()
                    raise AssertionError("filesystem lock was unexpectedly free")
                new_lock_confirmed_busy.set()
            real_lock.acquire()
            if threading.current_thread().name == "new-monitor-generation":
                record_order("new_enter")
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            real_lock.release()
            return False

    def controlled_sort_unlocked(_path, **kwargs):
        cancel_flag = kwargs["cancel_flag"]
        with calls_lock:
            calls.append(cancel_flag)
            call_number = len(calls)

        if call_number == 1:
            record_order("old_enter")
            old_started.set()
            if not cancel_flag.wait(2):
                worker_errors.append("old generation did not receive cancellation")
            old_cancelled.set()
            if not allow_old_finish.wait(2):
                worker_errors.append("old generation was not released")
            record_order("old_exit")
            old_finished.set()
        elif call_number == 2:
            new_started.set()
        else:
            worker_errors.append(f"unexpected sort call number: {call_number}")

        return 0, 0, 0, 0

    def tracked_sort_directory(path, **kwargs):
        if kwargs.get("cancel_flag") is second_event:
            new_attempted.set()
        return real_sort_directory(path, **kwargs)

    # Keep the real sort_directory wrapper and its filesystem_operation lock.
    # Only replace the unlocked filesystem implementation used underneath it.
    monkeypatch.setattr(sorter, "_sort_directory_unlocked", controlled_sort_unlocked)
    monkeypatch.setattr(operation_lock, "_FILESYSTEM_OPERATION_LOCK", ObservedFilesystemLock())
    monkeypatch.setattr(app_module, "sort_directory", tracked_sort_directory)

    old_monitor = _start(app)
    first_event = app.current_monitor_event
    old_worker = threading.Thread(
        target=old_monitor._sort_callback, args=(app.path,)
    )
    new_worker = None

    try:
        old_worker.start()
        assert old_started.wait(2), "old generation did not enter sorting"

        _stop(app)
        new_monitor = _start(app)
        second_event = app.current_monitor_event
        assert second_event is not None
        assert first_event is not second_event

        new_worker = threading.Thread(
            target=new_monitor._sort_callback,
            args=(app.path,),
            name="new-monitor-generation",
        )
        new_worker.start()

        # The new callback reaches the real serialization wrapper while the
        # cancelled old operation still owns filesystem_operation().
        assert new_attempted.wait(2), "new generation did not attempt sorting"
        assert new_lock_confirmed_busy.wait(2), (
            "new generation did not prove the real filesystem lock was held"
        )
        assert old_cancelled.wait(2), "old generation did not observe cancellation"

        allow_old_finish.set()
        assert old_finished.wait(2), "old generation did not finish"
        assert new_started.wait(2), "new generation did not enter sorting"

        old_worker.join(2)
        new_worker.join(2)

        assert not old_worker.is_alive(), "old worker did not terminate"
        assert not new_worker.is_alive(), "new worker did not terminate"
        assert len(calls) == 2, f"expected two sort calls, received {len(calls)}"
        assert calls[0] is first_event
        assert calls[1] is second_event
        assert first_event.is_set()
        assert not second_event.is_set()
        assert worker_errors == []
        assert order == ["old_enter", "old_exit", "new_enter"], (
            f"filesystem operation order was not serialized: {order}"
        )
    finally:
        allow_old_finish.set()
        first_event.set()
        if app.is_monitoring:
            _stop(app)
        if old_worker.ident is not None:
            old_worker.join(2)
        if new_worker is not None and new_worker.ident is not None:
            new_worker.join(2)




def test_watchdog_thread_start_failure_uses_nonblocking_stop(monkeypatch, tmp_path):
    import gui.app as app_module

    requested = []
    finalized = []
    class FakeWatchdogMonitor:
        def __init__(self, callback):
            self._lock = threading.Lock()
            self.is_monitoring = True
        def start(self, _path):
            pass
        def request_stop(self):
            requested.append(True)
            self.is_monitoring = False
        def stop(self, *, wait=True):
            finalized.append(wait)

    app = MonitorHarness(tmp_path)
    app.config["monitoring"]["use_watchdog"] = True
    monkeypatch.setattr(app_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(app_module, "WatchdogMonitor", FakeWatchdogMonitor)

    real_start = threading.Thread.start
    def fail_stop_worker(thread):
        if thread.name == "watchdog-stop-worker":
            raise RuntimeError("simulated thread resource exhaustion")
        return real_start(thread)
    monkeypatch.setattr(threading.Thread, "start", fail_stop_worker)

    SmartSorterApp.toggle_monitoring(app)
    SmartSorterApp.toggle_monitoring(app)

    assert requested == [True]
    assert finalized == []
    assert app.current_monitor_event is None
    assert len(app._pending_watchdog_stops) == 1
    assert app._retired_monitor_locks
    assert any(lock.locked() for lock in app._retired_monitor_locks)


def test_polling_stop_cancels_real_scheduled_job(tmp_path, monkeypatch):
    scheduled = {}
    cancelled = []
    def after(_delay, callback):
        scheduled["callback"] = callback
        return "poll-job-1"
    def after_cancel(job):
        cancelled.append(job)

    monitor = PollMonitor(lambda _path: None)
    monitor.set_scheduler(after, after_cancel)
    monkeypatch.setattr(monitor, "_try_sort", lambda _path: None)
    monitor.start(str(tmp_path), 250)

    assert "callback" in scheduled
    monitor.stop()
    assert cancelled == ["poll-job-1"]
    assert not monitor.is_monitoring


def test_monitor_start_failure_cleans_generation(monkeypatch, tmp_path):
    import gui.app as app_module

    class FailingWatchdogMonitor:
        def __init__(self, callback):
            self.callback = callback
            self._lock = threading.Lock()
            self.requested = False
            self.finalized = threading.Event()
        def start(self, _path):
            raise RuntimeError("simulated observer startup failure")
        def request_stop(self):
            self.requested = True
        def stop(self, *, wait=True):
            self.finalized.set()

    instances = []
    app = MonitorHarness(tmp_path)
    app.config["monitoring"]["use_watchdog"] = True
    monkeypatch.setattr(app_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(
        app_module,
        "WatchdogMonitor",
        lambda callback: instances.append(FailingWatchdogMonitor(callback)) or instances[-1],
    )
    errors = []
    monkeypatch.setattr(app_module.messagebox, "showerror",
                        lambda *args: errors.append(args))

    SmartSorterApp.toggle_monitoring(app)

    assert app.current_monitor_event is None
    assert app.poll_monitor is None
    assert app.watchdog_monitor is None
    assert not app.is_monitoring
    assert errors
    assert instances[0].requested
    assert instances[0].finalized.wait(2)
    failed_generation_event = instances[0].callback.__defaults__[0]
    assert failed_generation_event.is_set()



def test_shutdown_uses_one_poll_chain_and_warns_after_deadline(tmp_path, monkeypatch):
    import gui.app as app_module

    app = MonitorHarness(tmp_path)
    app._closing = True
    app._close_started_at = 100.0
    app.sorting_lock.acquire()
    monkeypatch.setattr(app_module.time, "monotonic", lambda: 131.0)

    SmartSorterApp._finish_close_when_idle(app)
    SmartSorterApp._finish_close_when_idle(app)

    assert app._close_warning_shown
    assert app.shutdown_timeout_calls == [False]
    assert len(app.scheduled) == 1
    assert app.scheduled[0][0] == 1000
    assert app._close_poll_after_id == 1

    app.sorting_lock.release()
    _delay, callback = app.scheduled.pop(0)
    callback()

    assert app.destroyed
    assert app._close_poll_after_id is None


def test_close_retries_watchdog_finalizer_after_worker_start_failure(tmp_path):
    app = MonitorHarness(tmp_path)
    stopped = threading.Event()

    class RetryableMonitor:
        def stop(self, *, wait=True):
            stopped.set()
            return True

    monitor = RetryableMonitor()
    stop_lock = threading.Lock()
    stop_lock.acquire()
    app._retired_monitor_locks.append(stop_lock)
    app._pending_watchdog_stops.append((monitor, stop_lock))

    SmartSorterApp._retry_pending_watchdog_stops(app)

    assert stopped.wait(2)
    for _ in range(100):
        if not stop_lock.locked():
            break
        threading.Event().wait(0.01)

    assert not stop_lock.locked()
    assert app._pending_watchdog_stops == []


def test_watchdog_finalizer_retains_lock_when_observer_is_still_alive(monkeypatch, tmp_path):
    import monitoring.watchdog_monitor as watchdog_module
    from monitoring.watchdog_monitor import WatchdogMonitor

    class LiveObserver:
        def schedule(self, _handler, _path, recursive=False):
            pass
        def start(self):
            pass
        def stop(self):
            pass
        def join(self, timeout=None):
            pass
        def is_alive(self):
            return True

    observer = LiveObserver()
    monkeypatch.setattr(watchdog_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(watchdog_module, "Observer", lambda: observer)

    monitor = WatchdogMonitor(lambda _path: None)
    monitor.start(str(tmp_path))
    monitor.request_stop()

    assert monitor.stop(wait=True) is False
    assert monitor._observer is observer
    assert monitor._event_handler is not None


def test_watchdog_request_stop_does_not_stop_or_join_observer(monkeypatch, tmp_path):
    import monitoring.watchdog_monitor as watchdog_module
    from monitoring.watchdog_monitor import WatchdogMonitor

    class FakeObserver:
        def __init__(self):
            self.handler = None
            self.started = False
            self.stop_calls = 0
            self.join_calls = 0
        def schedule(self, handler, _path, recursive=False):
            self.handler = handler
        def start(self):
            self.started = True
        def stop(self):
            self.stop_calls += 1
        def join(self, timeout=None):
            self.join_calls += 1
        def is_alive(self):
            return self.started and self.stop_calls == 0

    observer = FakeObserver()
    monkeypatch.setattr(watchdog_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(watchdog_module, "Observer", lambda: observer)

    monitor = WatchdogMonitor(lambda _path: None)
    monitor.start(str(tmp_path))
    handler = monitor._event_handler

    monitor.request_stop()

    assert not monitor.is_monitoring
    assert handler._stopped
    assert observer.stop_calls == 0
    assert observer.join_calls == 0
    # Keep the observer reachable until its background finalizer has joined it.
    assert monitor._observer is observer
    assert monitor._event_handler is handler


def test_watchdog_final_stop_runs_on_worker_and_releases_observer(monkeypatch, tmp_path):
    import monitoring.watchdog_monitor as watchdog_module
    from monitoring.watchdog_monitor import WatchdogMonitor

    class FakeObserver:
        def __init__(self):
            self.handler = None
            self.started = False
            self.stop_thread_id = None
            self.join_thread_id = None
        def schedule(self, handler, _path, recursive=False):
            self.handler = handler
        def start(self):
            self.started = True
        def stop(self):
            self.stop_thread_id = threading.get_ident()
        def join(self, timeout=None):
            self.join_thread_id = threading.get_ident()
        def is_alive(self):
            return False

    observer = FakeObserver()
    monkeypatch.setattr(watchdog_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(watchdog_module, "Observer", lambda: observer)

    monitor = WatchdogMonitor(lambda _path: None)
    monitor.start(str(tmp_path))
    monitor.request_stop()

    worker_id = []
    worker = threading.Thread(
        target=lambda: (worker_id.append(threading.get_ident()), monitor.stop()),
        name="watchdog-finalizer-test",
    )
    worker.start()
    worker.join(timeout=2)

    assert not worker.is_alive()
    assert observer.stop_thread_id == worker_id[0]
    assert observer.join_thread_id == worker_id[0]
    assert monitor._observer is None
    assert monitor._event_handler is None
    assert not monitor.is_monitoring


def test_watchdog_partial_start_failure_retains_observer_for_finalizer(
    monkeypatch, tmp_path
):
    import monitoring.watchdog_monitor as watchdog_module
    from monitoring.watchdog_monitor import WatchdogMonitor

    class PartiallyStartedObserver:
        def __init__(self):
            self.stop_calls = 0
            self.join_calls = 0
        def schedule(self, _handler, _path, recursive=False):
            pass
        def start(self):
            raise RuntimeError("simulated partial observer startup")
        def stop(self):
            self.stop_calls += 1
        def join(self, timeout=None):
            self.join_calls += 1
        def is_alive(self):
            return False

    observer = PartiallyStartedObserver()
    monkeypatch.setattr(watchdog_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(watchdog_module, "Observer", lambda: observer)

    monitor = WatchdogMonitor(lambda _path: None)
    try:
        monitor.start(str(tmp_path))
    except RuntimeError as exc:
        assert "partial observer startup" in str(exc)
    else:
        raise AssertionError("Observer.start() failure was not propagated")

    assert monitor._observer is observer
    handler = monitor._event_handler
    assert handler is not None
    monitor.request_stop()

    worker = threading.Thread(target=monitor.stop, name="watchdog-partial-start-finalizer")
    worker.start()
    worker.join(timeout=2)

    assert not worker.is_alive()
    assert observer.stop_calls == 1
    assert observer.join_calls == 1
    assert monitor._observer is None
    assert monitor._event_handler is None
    assert handler._stopped


def test_shutdown_keeps_durable_logs_after_watchdog_stop(tmp_path, monkeypatch):
    import gui.app as app_module

    logger = logging.getLogger("SmartSorterPro")
    previous_handlers = list(logger.handlers)
    for existing in previous_handlers:
        logger.removeHandler(existing)

    app = MonitorHarness(tmp_path)
    app._ui_pump_after_id = None
    monkeypatch.setenv("APPDATA", str(tmp_path))
    SmartSorterApp._setup_logging(app)
    log_path = tmp_path / "SmartSorterPro" / "logs" / "app.log"

    displayed = []
    app._append_log_batch = lambda messages: displayed.extend(messages)

    stop_entered = threading.Event()
    release_stop = threading.Event()

    class LoggingWatchdogMonitor:
        def __init__(self, callback):
            self._lock = threading.Lock()
            self.is_monitoring = False
        def start(self, _path):
            self.is_monitoring = True
        def request_stop(self):
            self.is_monitoring = False
        def stop(self, *, wait=True):
            stop_entered.set()
            assert release_stop.wait(2)
            logger.warning("final watchdog shutdown diagnostic")
            self.is_monitoring = False

    app.config["monitoring"]["use_watchdog"] = True
    monkeypatch.setattr(app_module, "WATCHDOG_AVAILABLE", True)
    monkeypatch.setattr(app_module, "WatchdogMonitor", LoggingWatchdogMonitor)

    try:
        SmartSorterApp.toggle_monitoring(app)
        SmartSorterApp._on_close(app)
        assert stop_entered.wait(2)
        assert app.log_handler is not None
        assert app.file_log_handler is not None

        release_stop.set()
        for _ in range(100):
            if app.scheduled:
                _delay, callback = app.scheduled.pop(0)
                callback()
            if app.destroyed:
                break
            threading.Event().wait(0.01)

        assert app.destroyed
        assert "final watchdog shutdown diagnostic" in log_path.read_text(
            encoding="utf-8"
        )
        assert any("final watchdog shutdown diagnostic" in message for message in displayed)
        assert app.log_handler is None
        assert app.file_log_handler is None
    finally:
        release_stop.set()
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            if handler not in previous_handlers:
                handler.close()
        for handler in previous_handlers:
            logger.addHandler(handler)



def test_app_polling_stop_cancels_scheduled_callback(tmp_path, monkeypatch):
    app = MonitorHarness(tmp_path)
    monkeypatch.setattr(PollMonitor, "_snapshot", staticmethod(lambda _path: ()))
    monkeypatch.setattr(PollMonitor, "_try_sort", lambda _self, _path: None)

    monitor = _start(app)
    assert app.scheduled
    scheduled_job_id = len(app.scheduled)

    _stop(app)

    assert app.cancelled_jobs == [scheduled_job_id]
    assert not monitor.is_monitoring


def test_repeated_polling_stop_start_prunes_generation_locks(tmp_path, monkeypatch):
    app = MonitorHarness(tmp_path)
    monkeypatch.setattr(PollMonitor, "_run_loop", lambda self: None)

    for _ in range(5):
        monitor = _start(app)
        assert monitor._lock in app._retired_monitor_locks
        _stop(app)
        assert app._retired_monitor_locks == []



def test_real_watchdog_observer_receives_event_and_stops_cleanly(tmp_path):
    """Exercise watchdog's real Observer/emitter threads, not a fake monitor."""
    import pytest

    if not WATCHDOG_AVAILABLE:
        pytest.skip("watchdog dependency is not installed")

    callback_seen = threading.Event()
    callback_paths = []
    monitor = WatchdogMonitor(
        lambda path: (callback_paths.append(path), callback_seen.set())
    )

    monitor.start(str(tmp_path))
    observer = monitor._observer
    assert observer is not None
    assert observer.is_alive()

    (tmp_path / "watchdog-integration.txt").write_text("event", encoding="utf-8")
    assert callback_seen.wait(5), "real Watchdog observer did not deliver a file event"
    assert callback_paths == [str(tmp_path)]

    stopped = threading.Event()
    stop_errors = []

    def stop_observer():
        try:
            assert monitor.stop(wait=True) is True
        except Exception as exc:  # surfaced in the test thread
            stop_errors.append(exc)
        finally:
            stopped.set()

    worker = threading.Thread(target=stop_observer, daemon=True)
    worker.start()
    assert stopped.wait(8), "real Watchdog observer did not stop within the test bound"
    worker.join(0.1)

    assert stop_errors == []
    assert monitor._observer is None
    assert monitor._event_handler is None
    assert not observer.is_alive()


def test_shutdown_finalization_is_idempotent_even_when_cleanup_raises(monkeypatch):
    import gui.app as app_module

    isolated_logger = logging.Logger("shutdown-idempotency-test")
    monkeypatch.setattr(app_module, "logger", isolated_logger)

    class BrokenDispatcher:
        def close(self):
            raise RuntimeError("dispatcher close failure")

    class FakeApp:
        _shutdown_finalized = False
        log_handler = None
        file_log_handler = None
        _ui_event_dispatcher = BrokenDispatcher()

        def __init__(self):
            self.destroy_calls = 0

        def destroy(self):
            self.destroy_calls += 1

    app = FakeApp()
    SmartSorterApp._finalize_shutdown(app)
    SmartSorterApp._finalize_shutdown(app)

    assert app._shutdown_finalized is True
    assert app.destroy_calls == 1


def test_shutdown_deadline_does_not_force_exit_during_file_operation():
    class FakeApp:
        SHUTDOWN_DEADLINE_SECONDS = 30
        _closing = True
        _shutdown_finalized = False
        _close_started_at = 0.0
        _close_warning_shown = False
        _close_poll_after_id = None
        _ui_pump_after_id = None
        sorting_lock = threading.Lock()
        _monitor_locks_guard = threading.Lock()
        _retired_monitor_locks = []
        _watchdog_stop_locks = []
        _pending_watchdog_stops = []
        poll_monitor = None
        watchdog_monitor = None

        def __init__(self):
            self.sorting_lock.acquire()
            self.scheduled = []
            self.force_allowed = None

        def _dispatch_ui_events(self, *, closing=False):
            pass

        def _retry_pending_watchdog_stops(self):
            pass

        def _shutdown_locks(self):
            return SmartSorterApp._shutdown_locks(self)

        def _log_shutdown_error(self, message):
            return SmartSorterApp._log_shutdown_error(self, message)

        def _schedule_close_poll(self, delay_ms=100):
            self.scheduled.append(delay_ms)

        def _show_shutdown_timeout(self, *, force_allowed):
            self.force_allowed = force_allowed

    app = FakeApp()
    # Make the deadline elapsed without sleeping.
    import gui.app as app_module
    original_monotonic = app_module.time.monotonic
    app_module.time.monotonic = lambda: 100.0
    try:
        app._close_started_at = 0.0
        SmartSorterApp._finish_close_when_idle(app)
    finally:
        app_module.time.monotonic = original_monotonic

    assert app.force_allowed is False
    assert app.scheduled == [1000]
    assert app.sorting_lock.locked()
