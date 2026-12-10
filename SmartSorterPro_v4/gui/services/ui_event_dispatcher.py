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
UI_EVENT_ANALYSIS_DONE = "analysis_done"
UI_EVENT_OPERATION_PROGRESS = "operation_progress"
UI_EVENT_MONITOR_TRANSITION_DONE = "monitor_transition_done"
_COALESCED_MARKER = "__coalesced__"


@dataclass(frozen=True, slots=True)
class OperationProgress:
    """Authoritative progress snapshot associated with one operation."""

    operation_id: str
    state: str
    progress: float | None
    completed: int | None
    total: int | None
    message: str
    cancellable: bool

    def __post_init__(self):
        if not isinstance(self.operation_id, str) or not self.operation_id.strip():
            raise ValueError("operation_id must be a non-empty string")
        if not isinstance(self.state, str) or not self.state.strip():
            raise ValueError("state must be a non-empty string")
        if self.progress is not None:
            if isinstance(self.progress, bool) or not isinstance(self.progress, (int, float)):
                raise ValueError("progress must be a number or None")
            if not 0.0 <= float(self.progress) <= 1.0:
                raise ValueError("progress must be between 0 and 1")
        for name, value in (("completed", self.completed), ("total", self.total)):
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError(f"{name} must be a non-negative integer or None")
        if (
            self.completed is not None and self.total is not None
            and self.completed > self.total
        ):
            raise ValueError("completed cannot exceed total")
        if not isinstance(self.message, str):
            raise TypeError("message must be a string")
        if not isinstance(self.cancellable, bool):
            raise TypeError("cancellable must be a boolean")


@dataclass(frozen=True)
class UIEvent:
    """A small immutable event envelope; payload values must be thread-safe."""

    name: str
    args: tuple[object, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("UI event name must be a non-empty string")
        if not isinstance(self.args, tuple):
            raise TypeError("event args must be a tuple")


class UIEventDispatcher:
    """FIFO event handoff with close gate and keyed latest-value coalescing.

    Closing rejects new events but deliberately preserves already queued
    events. Coalesced progress updates keep one queue marker per operation,
    preventing a large scan from creating an unbounded progress backlog.
    """

    def __init__(self) -> None:
        self._events: SimpleQueue[UIEvent] = SimpleQueue()
        self._state_lock = Lock()
        self._closed = False
        self._coalesced_events: dict[str, UIEvent] = {}
        self._coalesced_queued: set[str] = set()

    def publish(self, event: UIEvent) -> bool:
        """Publish an event from any thread; return False after close()."""
        if not isinstance(event, UIEvent):
            raise TypeError("event must be a UIEvent instance")
        with self._state_lock:
            if self._closed:
                return False
            self._events.put(event)
            return True

    def publish_coalesced(self, key: str, event: UIEvent) -> bool:
        """Keep only the latest pending event for a key while preserving FIFO position."""
        if not isinstance(key, str) or not key.strip():
            raise ValueError("coalescing key must be a non-empty string")
        if not isinstance(event, UIEvent):
            raise TypeError("event must be a UIEvent instance")
        with self._state_lock:
            if self._closed:
                return False
            self._coalesced_events[key] = event
            if key not in self._coalesced_queued:
                self._coalesced_queued.add(key)
                self._events.put(UIEvent(_COALESCED_MARKER, (key,)))
            return True

    def drain(self, limit: int = 100) -> list[UIEvent]:
        """Return up to limit pending events in FIFO order."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")

        drained: list[UIEvent] = []
        for _ in range(limit):
            try:
                event = self._events.get_nowait()
            except Empty:
                break
            if event.name == _COALESCED_MARKER:
                key = event.args[0]
                with self._state_lock:
                    latest = self._coalesced_events.pop(key, None)
                    self._coalesced_queued.discard(key)
                if latest is not None:
                    drained.append(latest)
            else:
                drained.append(event)
        return drained

    def close(self) -> None:
        """Reject future publications while leaving queued events readable."""
        with self._state_lock:
            self._closed = True

    @property
    def is_closed(self) -> bool:
        with self._state_lock:
            return self._closed
