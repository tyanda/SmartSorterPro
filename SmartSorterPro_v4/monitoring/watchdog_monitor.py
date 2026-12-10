"""Мониторинг файловой системы через watchdog (необязательная зависимость)."""

import logging
import os
import threading
from typing import Callable

from core.path_utils import is_reparse_point

logger = logging.getLogger("SmartSorterPro")

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    Observer = None
    WATCHDOG_AVAILABLE = False

    class FileSystemEventHandler:
        """Fallback base class, позволяющий импортировать модуль без watchdog."""
        pass

    logger.warning("watchdog не установлен; реактивный мониторинг недоступен.")


class SortEventHandler(FileSystemEventHandler):
    """Debounce событий файловой системы с безопасной остановкой таймеров."""

    def __init__(
        self,
        sort_callback: Callable[[str], None],
        lock: threading.Lock,
        watch_path: str | None = None,
    ):
        super().__init__()
        self._sort_callback = sort_callback
        self._lock = lock
        self._watch_path = os.path.abspath(watch_path) if watch_path else None
        self._debounce_timers: dict[str, threading.Timer] = {}
        self._timers_lock = threading.Lock()
        self._stopped = False

    def on_created(self, event):
        if not event.is_directory:
            self._debounce_and_sort(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self._debounce_and_sort(event.src_path)

    def on_moved(self, event):
        """Обрабатывает перемещение файла, включая запись в наблюдаемую папку."""
        if not event.is_directory:
            self._debounce_and_sort(event.dest_path)

    def _debounce_and_sort(self, src_path: str):
        with self._timers_lock:
            if self._stopped:
                return
            previous = self._debounce_timers.pop(src_path, None)
            if previous:
                previous.cancel()
            timer = threading.Timer(1.0, self._try_sort, args=[src_path])
            timer.daemon = True
            self._debounce_timers[src_path] = timer
            timer.start()

    def _try_sort(self, src_path: str):
        # Keep the stopped check and callback-lock acquisition atomic with
        # stop(): once stop() returns, no timer can start a new sort callback.
        with self._timers_lock:
            self._debounce_timers.pop(src_path, None)
            if self._stopped:
                return
            acquired = self._lock.acquire(blocking=False)
            if not acquired:
                logger.debug("Watchdog: сортировка занята; повтор события запланирован")
                retry = threading.Timer(1.0, self._try_sort, args=[src_path])
                retry.daemon = True
                self._debounce_timers[src_path] = retry
                retry.start()
                return
        try:
            # Non-recursive observer watches one directory. A move destination
            # can be inside a child category; always re-scan the watched root,
            # never accidentally sort that child directory as a new root.
            directory = self._watch_path or (
                src_path if os.path.isdir(src_path) else os.path.dirname(src_path)
            )
            self._sort_callback(directory)
        except Exception:
            logger.exception("Ошибка сортировки из watchdog")
        finally:
            self._lock.release()

    def stop(self):
        with self._timers_lock:
            self._stopped = True
            timers = list(self._debounce_timers.values())
            self._debounce_timers.clear()
        for timer in timers:
            timer.cancel()


class WatchdogMonitor:
    """Обёртка Observer; безопасно работает при отсутствии watchdog."""

    def __init__(self, sort_callback: Callable[[str], None]):
        self._sort_callback = sort_callback
        self._lock = threading.Lock()
        self._observer = None
        self._event_handler = None
        self._is_monitoring = False

    @property
    def is_monitoring(self) -> bool:
        return self._is_monitoring

    @property
    def is_quiescent(self) -> bool:
        observer = self._observer
        observer_stopped = observer is None or not observer.is_alive()
        return not self._is_monitoring and observer_stopped and not self._lock.locked()

    @property
    def is_available(self) -> bool:
        return WATCHDOG_AVAILABLE

    def start(self, path: str):
        if not WATCHDOG_AVAILABLE:
            logger.error("watchdog не установлен; выберите polling мониторинг.")
            return
        if self._observer is not None:
            if self._observer.is_alive():
                raise RuntimeError(
                    "Предыдущий поток Watchdog ещё не завершился; повторный запуск запрещён."
                )
            self._observer = None
            self._event_handler = None
        if not os.path.isdir(path) or is_reparse_point(path):
            raise NotADirectoryError(path)
        handler = SortEventHandler(self._sort_callback, self._lock, watch_path=path)
        observer = Observer()
        observer.schedule(handler, path, recursive=False)
        try:
            observer.start()
        except Exception:
            handler.stop()
            try:
                observer.stop()
                if observer.is_alive():
                    observer.join(timeout=5)
            except Exception:
                logger.exception("Ошибка очистки Watchdog после неудачного запуска")
            if observer.is_alive():
                self._event_handler = handler
                self._observer = observer
            raise
        self._event_handler = handler
        self._observer = observer
        self._is_monitoring = True
        logger.info("Watchdog мониторинг запущен: %s", path)

    def stop(self, timeout: float = 5.0) -> bool:
        """Stop the observer and report whether its thread has really exited."""
        self._is_monitoring = False
        handler, observer = self._event_handler, self._observer
        handler_failed = False
        if handler:
            try:
                handler.stop()
            except Exception:
                handler_failed = True
                logger.exception("Ошибка остановки обработчика watchdog")
        if observer:
            try:
                observer.stop()
                if observer.is_alive():
                    observer.join(timeout=max(0.0, float(timeout)))
                if observer.is_alive():
                    logger.warning(
                        "Поток watchdog не завершился за отведённое время"
                    )
                    return False
            except Exception:
                logger.exception("Ошибка при остановке watchdog")
                return False
        self._event_handler = None
        self._observer = None
        logger.info("Watchdog мониторинг остановлен.")
        return not handler_failed
