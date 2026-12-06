import threading
from types import SimpleNamespace

from gui.app import SmartSorterApp


class _Monitor:
    def __init__(self):
        self._lock = threading.Lock()


def _app_with_locks():
    callbacks = []
    destroyed = []
    app = SimpleNamespace(
        sorting_lock=threading.Lock(),
        poll_monitor=_Monitor(),
        watchdog_monitor=_Monitor(),
        after=lambda delay, callback: callbacks.append((delay, callback)),
        destroy=lambda: destroyed.append(True),
    )
    app._finish_close_when_idle = lambda: SmartSorterApp._finish_close_when_idle(app)
    return app, callbacks, destroyed


def test_close_waits_for_manual_sort_or_undo_lock():
    app, callbacks, destroyed = _app_with_locks()
    app.sorting_lock.acquire()

    SmartSorterApp._finish_close_when_idle(app)

    assert destroyed == []
    assert len(callbacks) == 1
    assert callbacks[0][0] == 100

    app.sorting_lock.release()
    callbacks.pop()[1]()

    assert destroyed == [True]


def test_close_waits_for_each_monitor_callback_lock():
    for monitor_name in ("poll_monitor", "watchdog_monitor"):
        app, callbacks, destroyed = _app_with_locks()
        lock = getattr(app, monitor_name)._lock
        lock.acquire()

        SmartSorterApp._finish_close_when_idle(app)

        assert destroyed == []
        assert len(callbacks) == 1

        lock.release()
        callbacks.pop()[1]()

        assert destroyed == [True]


def test_sort_completion_releases_lock_without_touching_ui_during_close():
    released = []
    app = SimpleNamespace(
        _closing=True,
        _release_sort_lock=lambda: released.append(True),
    )

    SmartSorterApp._sorting_done(app, 1, 0, 0, 0, False)

    assert released == [True]


def test_undo_completion_releases_lock_without_touching_ui_during_close():
    released = []
    app = SimpleNamespace(
        _closing=True,
        _release_sort_lock=lambda: released.append(True),
    )

    SmartSorterApp._undo_done(app, 1, 0)

    assert released == [True]
