"""Metadata-driven polling monitor with cancellable Tk callbacks."""

import logging
import os
import threading
from typing import Callable, Optional

from core.path_utils import is_reparse_point

logger = logging.getLogger("SmartSorterPro")


class PollMonitor:
    """Poll one directory and rescan only when its top-level metadata changes."""

    def __init__(self, sort_callback: Callable[[str], None]):
        self._sort_callback = sort_callback
        self._lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._is_monitoring = False
        self._monitor_job: Optional[str] = None
        self._after_func: Optional[Callable] = None
        self._after_cancel_func: Optional[Callable] = None
        self._path = ""
        self._interval_ms = 5000
        self._last_snapshot = None
        self._idle_cycles = 0
        self._max_idle_cycles = 12

    def set_scheduler(self, after_func: Callable, after_cancel_func: Optional[Callable] = None):
        """Set Tk's after/after_cancel callbacks."""
        self._after_func = after_func
        owner = getattr(after_func, "__self__", None)
        self._after_cancel_func = after_cancel_func or getattr(owner, "after_cancel", None)

    @property
    def is_monitoring(self) -> bool:
        with self._state_lock:
            return self._is_monitoring

    @property
    def is_quiescent(self) -> bool:
        with self._state_lock:
            active = self._is_monitoring
        return not active and not self._lock.locked()

    @staticmethod
    def _snapshot(path: str):
        """Capture cheap metadata for immediate children; never reads file data."""
        try:
            entries_snapshot = []
            with os.scandir(path) as entries:
                for entry in entries:
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if is_reparse_point(entry.path, info):
                        continue
                    entries_snapshot.append((
                        entry.name,
                        info.st_mode,
                        info.st_size,
                        info.st_mtime_ns,
                        getattr(info, "st_ctime_ns", 0),
                    ))
            return tuple(sorted(entries_snapshot))
        except OSError as exc:
            logger.debug("Не удалось получить polling snapshot: %s", exc)
            return None

    def start(self, path: str, interval_ms: int = 5000):
        if not path or not os.path.isdir(path) or is_reparse_point(path):
            raise NotADirectoryError(path)
        with self._state_lock:
            if self._is_monitoring:
                logger.warning("Polling мониторинг уже запущен")
                return
            self._is_monitoring = True
            self._path = os.path.abspath(path)
            self._interval_ms = max(250, int(interval_ms))
            self._last_snapshot = None
            self._idle_cycles = 0
        logger.info(
            "Запущено слежение за папкой: %s (интервал: %d мс)",
            self._path, self._interval_ms,
        )
        try:
            self._run_loop()
            if not self.is_monitoring:
                raise RuntimeError("Polling monitor failed to start.")
        except Exception:
            self.stop()
            raise

    def stop(self):
        with self._state_lock:
            self._is_monitoring = False
            job = self._monitor_job
            self._monitor_job = None
        if job and self._after_cancel_func:
            try:
                self._after_cancel_func(job)
            except Exception as exc:
                logger.debug("Не удалось отменить polling callback: %s", exc)
        logger.info("Автоматическое слежение остановлено.")
        return self.is_quiescent

    def _run_loop(self):
        if not self.is_monitoring:
            return
        worker = threading.Thread(target=self._try_sort, args=(self._path,), daemon=True)
        try:
            worker.start()
        except RuntimeError:
            with self._state_lock:
                self._is_monitoring = False
            logger.exception("Не удалось запустить polling worker")
            return
        if self._after_func and self.is_monitoring:
            try:
                job = self._after_func(self._interval_ms, self._run_loop)
            except Exception:
                with self._state_lock:
                    self._is_monitoring = False
                logger.exception("Не удалось запланировать следующий polling цикл")
                raise
            with self._state_lock:
                if self._is_monitoring:
                    self._monitor_job = job
                elif job and self._after_cancel_func:
                    self._after_cancel_func(job)

    def _try_sort(self, path: str):
        # Stop and worker acquisition are serialized. A callback already in
        # progress is allowed to finish; core.operation_lock serializes it with Undo.
        with self._state_lock:
            if not self._is_monitoring:
                return
            acquired = self._lock.acquire(blocking=False)
        if not acquired:
            logger.debug("Polling: сортировка уже выполняется, текущий цикл пропущен")
            return
        try:
            before = self._snapshot(path)
            if before is None:
                return
            if self._last_snapshot is not None and before == self._last_snapshot:
                self._idle_cycles += 1
                if self._idle_cycles < self._max_idle_cycles:
                    return
            self._idle_cycles = 0
            self._sort_callback(path)
            after = self._snapshot(path)
            if after is not None and self.is_monitoring:
                self._last_snapshot = after
        except Exception:
            logger.exception("Ошибка polling мониторинга")
        finally:
            self._lock.release()
