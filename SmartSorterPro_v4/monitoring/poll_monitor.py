"""Мониторинг директории через polling с корректной отменой Tkinter after-job."""

import logging
import os
import threading
from typing import Callable, Optional

logger = logging.getLogger("SmartSorterPro")


class PollMonitor:
    """Периодический мониторинг без параллельных запусков сортировки."""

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

    def set_scheduler(self, after_func: Callable, after_cancel_func: Optional[Callable] = None):
        """Устанавливает root.after и root.after_cancel."""
        self._after_func = after_func
        owner = getattr(after_func, "__self__", None)
        self._after_cancel_func = after_cancel_func or getattr(owner, "after_cancel", None)

    @property
    def is_monitoring(self) -> bool:
        with self._state_lock:
            return self._is_monitoring

    def start(self, path: str, interval_ms: int = 5000):
        if not path:
            raise ValueError("Путь мониторинга не должен быть пустым")
        with self._state_lock:
            if self._is_monitoring:
                logger.warning("Polling мониторинг уже запущен")
                return
            self._is_monitoring = True
            self._path = path
            self._interval_ms = max(250, int(interval_ms))
            self._last_snapshot = None
        logger.info("Запущено слежение за папкой: %s (интервал: %d мс)", path, self._interval_ms)
        self._run_loop()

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

    def _run_loop(self):
        if not self.is_monitoring:
            return
        thread = threading.Thread(target=self._try_sort, args=(self._path,), daemon=True)
        thread.start()
        if self._after_func and self.is_monitoring:
            job = self._after_func(self._interval_ms, self._run_loop)
            with self._state_lock:
                if self._is_monitoring:
                    self._monitor_job = job
                elif job and self._after_cancel_func:
                    self._after_cancel_func(job)

    @staticmethod
    def _snapshot(path: str):
        """Return a cheap metadata snapshot; never reads file contents."""
        try:
            with os.scandir(path) as entries:
                return tuple(sorted(
                    (entry.name, entry.is_dir(follow_symlinks=False),
                     entry.stat(follow_symlinks=False).st_size,
                     entry.stat(follow_symlinks=False).st_mtime_ns)
                    for entry in entries
                ))
        except OSError as exc:
            logger.debug("Не удалось получить polling snapshot: %s", exc)
            return None

    def _try_sort(self, path: str):
        # Serialize the stop check with lock acquisition. After stop() returns,
        # no new worker can acquire the callback lock behind the GUI close check.
        with self._state_lock:
            if not self._is_monitoring:
                return
            acquired = self._lock.acquire(blocking=False)
        if not acquired:
            logger.debug("Polling: сортировка уже выполняется, текущий цикл пропущен")
            return
        try:
            before = self._snapshot(path)
            if before is not None and self._last_snapshot == before:
                return
            self._sort_callback(path)
            after = self._snapshot(path)
            if after is not None:
                self._last_snapshot = after
        except Exception as exc:
            logger.exception("Ошибка polling мониторинга: %s", exc)
        finally:
            self._lock.release()
