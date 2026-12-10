"""Helpers for proving a monitor has no callback in flight before mode changes."""

from __future__ import annotations


def wait_for_monitor_quiescence(monitor, timeout: float = 30.0) -> bool:
    """Wait for the monitor callback lock and verify its stopped contract.

    The caller must invoke the monitor-specific stop method first. Polling's
    Tk scheduler cancellation must happen on the Tk thread; this helper is
    safe to run on the transition worker after that cancellation.
    """
    timeout = float(timeout)
    if timeout < 0:
        raise ValueError("timeout must be non-negative")

    lock = getattr(monitor, "_lock", None)
    if lock is not None:
        acquired = lock.acquire(timeout=timeout)
        if not acquired:
            return False
        lock.release()

    quiescent = getattr(monitor, "is_quiescent", None)
    if isinstance(quiescent, bool):
        return quiescent
    if callable(quiescent):
        return bool(quiescent())
    return not bool(getattr(monitor, "is_monitoring", False))
