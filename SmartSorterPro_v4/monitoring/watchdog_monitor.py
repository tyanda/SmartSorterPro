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
        self._state_lock = threading.RLock()
        self._finalize_lock = threading.Lock()

    @property
    def is_monitoring(self) -> bool:
        return self._is_monitoring

    @property
    def is_available(self) -> bool:
        return WATCHDOG_AVAILABLE

    def start(self, path: str):
        if not WATCHDOG_AVAILABLE:
            logger.error("watchdog не установлен; выберите polling мониторинг.")
            return
        if self._observer is not None:
            logger.warning("Watchdog уже запущен")
            return
        if not os.path.isdir(path) or is_reparse_point(path):
            raise NotADirectoryError(path)
        handler = SortEventHandler(self._sort_callback, self._lock, watch_path=path)
        observer = Observer()

        # Publish both objects before scheduling/starting. If Observer.start()
        # partially starts emitters and then raises, the app's background
        # finalizer must still be able to reach and stop that partial observer.
        with self._state_lock:
            self._event_handler = handler
            self._observer = observer
            self._is_monitoring = False

        try:
            observer.schedule(handler, path, recursive=False)
            observer.start()
        except Exception:
            handler.stop()
            raise

        with self._state_lock:
            self._is_monitoring = True
        logger.info("Watchdog мониторинг запущен: %s", path)

    def request_stop(self):
        """Disable new filesystem callbacks without stopping/joining Observer.

        Safe to call from the Tk thread: this method only closes the handler's
        callback gate and cancels pending debounce timers. Observer teardown is
        deliberately deferred to :meth:`stop` on a background worker.
        """
        with self._state_lock:
            self._is_monitoring = False
            handler = self._event_handler
        if handler is not None:
            handler.stop()

    def stop(self, *, wait: bool = True):
        """Finalize Observer shutdown.

        Call this method from a background thread. With wait=False it only
        requests shutdown and returns; it never calls Observer.stop(), whose
        Watchdog implementation may join emitter threads without a timeout.
        With wait=True it stops and joins the observer (up to five seconds).
        References are retained if the observer is still alive so shutdown can
        be retried and diagnostics are not lost.
        """
        self.request_stop()
        if not wait:
            logger.info("Watchdog остановлен: запрос принят, финализация отложена.")
            return False

        if not self._finalize_lock.acquire(blocking=False):
            logger.debug("Финализация Watchdog уже выполняется.")
            return False

        try:
            with self._state_lock:
                observer = self._observer
                handler = self._event_handler

            if observer is None:
                logger.info("Watchdog мониторинг остановлен.")
                return True

            try:
                # BaseObserver.stop() may synchronously join emitter threads.
                # This method must therefore run only on a background worker.
                observer.stop()
            except Exception:
                logger.exception("Ошибка при отправке команды остановки Watchdog")

            try:
                observer.join(timeout=5)
            except Exception:
                logger.exception("Ошибка ожидания завершения Watchdog")

            try:
                alive = observer.is_alive()
            except Exception:
                logger.exception("Не удалось проверить состояние потока Watchdog")
                alive = True

            if alive:
                logger.warning("Поток watchdog не завершился за 5 секунд; ссылки сохранены.")
                return False

            with self._state_lock:
                if self._observer is observer:
                    self._observer = None
                if self._event_handler is handler:
                    self._event_handler = None

            logger.info("Watchdog мониторинг остановлен.")
            return True
        finally:
            self._finalize_lock.release()
