"""Process-wide serialization for filesystem-mutating operations."""

from contextlib import contextmanager
import threading

_FILESYSTEM_OPERATION_LOCK = threading.RLock()


@contextmanager
def filesystem_operation():
    """Serialize sorting and Undo so their journals cannot race each other."""
    with _FILESYSTEM_OPERATION_LOCK:
        yield
