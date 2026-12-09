"""Thread-safe queue for delivering worker results to the Tk main thread.

This module deliberately does not import or call Tkinter. Worker threads may
publish immutable UIEvent values; the application drains them from its
existing main-thread UI pump.
"""

from dataclasses import dataclass
from queue import Empty, SimpleQueue
from threading import Lock


UI_EVENT_STATS = "stats"
UI_EVENT_SORTING_DONE = "sorting_done"
UI_EVENT_UNDO_DONE = "undo_done"


@dataclass(frozen=True)
class UIEvent:
    """A small immutable event envelope; payload values must be thread-safe."""

    name: str
    args: tuple[object, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("UI event name must be a non-empty string")
        if not isinstance(self.args, tuple):
            raise TypeError("UI event args must be a tuple")


class UIEventDispatcher:
    """FIFO event handoff with a close gate and non-destructive draining.

    Closing rejects new events but deliberately preserves already queued
    events. The application must drain completion events during shutdown so
    operation locks can be released before the Tk root is destroyed.
    """

    def __init__(self) -> None:
        self._events: SimpleQueue[UIEvent] = SimpleQueue()
        self._state_lock = Lock()
        self._closed = False

    def publish(self, event: UIEvent) -> bool:
        """Publish an event from any thread; return False after close()."""
        if not isinstance(event, UIEvent):
            raise TypeError("event must be a UIEvent instance")
        with self._state_lock:
            if self._closed:
                return False
            self._events.put(event)
            return True

    def drain(self, limit: int = 100) -> list[UIEvent]:
        """Return up to limit pending events in FIFO order."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")

        drained: list[UIEvent] = []
        for _ in range(limit):
            try:
                drained.append(self._events.get_nowait())
            except Empty:
                break
        return drained

    def close(self) -> None:
        """Reject future publications while leaving queued events readable."""
        with self._state_lock:
            self._closed = True

    @property
    def is_closed(self) -> bool:
        with self._state_lock:
            return self._closed
