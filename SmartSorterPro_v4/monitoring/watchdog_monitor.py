"""
Мониторинг директории через watchdog (реакция на реальные события ФС).

Использует Observer + FileSystemEventHandler из библиотеки watchdog
для мгновенной реакции на создание/изменение файлов.

Зависимость: pip install watchdog
"""

import logging
import os
import threading
from typing import Callable, Optional

logger = logging.getLogger("SmartSorterPro")

# Попытка импорта watchdog
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler

    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    logger.warning(
        "watchdog не установлен. Используйте 'pip install watchdog' "
        "для реактивного мониторинга."
    )


class SortEventHandler(FileSystemEventHandler):
    """
    Обработчик событий файловой системы для watchdog.

    Запускает сортировку при создании или изменении файлов.
    """

    def __init__(self, sort_callback: Callable[[str], None], lock: threading.Lock):
        """
        Args:
            sort_callback: Функция сортировки, принимающая путь к директории
            lock: Блокировка для предотвращения гонок
        """
        super().__init__()
        self._sort_callback = sort_callback
        self._lock = lock
        self._debounce_timers: dict[str, threading.Timer] = {}

    def on_created(self, event):
        """Вызывается при создании файла."""
        if not event.is_directory:
            self._debounce_and_sort(event.src_path)

    def on_modified(self, event):
        """Вызывается при изменении файла."""
        if not event.is_directory:
            self._debounce_and_sort(event.src_path)

    def _debounce_and_sort(self, src_path: str):
        """
        Debounce-механизм: ждём 1 секунду после последнего события,
        затем запускаем сортировку.

        Предотвращает множественные запуски при массовом копировании.
        """
        # Отменяем предыдущий таймер для этого пути
        if src_path in self._debounce_timers:
            self._debounce_timers[src_path].cancel()

        # Создаём новый таймер
        timer = threading.Timer(1.0, self._try_sort, args=[src_path])
        timer.daemon = True
        self._debounce_timers[src_path] = timer
        timer.start()

    def _try_sort(self, src_path: str):
        """Пытается запустить сортировку с блокировкой."""
        # Очищаем таймер
        self._debounce_timers.pop(src_path, None)

        if not self._lock.acquire(blocking=False):
            logger.debug("Watchdog: сортировка уже выполняется, пропускаем")
            return

        try:
            directory = (
                src_path if os.path.isdir(src_path) else os.path.dirname(src_path)
            )
            logger.debug("Watchdog: запуск сортировки для %s", directory)
            self._sort_callback(directory)
        except Exception as e:
            logger.error("Ошибка в watchdog: %s", e)
        finally:
            self._lock.release()


class WatchdogMonitor:
    """
    Мониторинг директории через watchdog Observer.

    Реагирует на реальные события файловой системы (создание, изменение).
    Требует установки: pip install watchdog
    """

    def __init__(self, sort_callback: Callable[[str], None]):
        """
        Args:
            sort_callback: Функция, вызываемая для сортировки.
                           Принимает путь к директории.
        """
        self._sort_callback = sort_callback
        self._lock = threading.Lock()
        self._observer = None
        self._is_monitoring = False

    @property
    def is_monitoring(self) -> bool:
        return self._is_monitoring

    @property
    def is_available(self) -> bool:
        """Проверяет, доступен ли watchdog."""
        return WATCHDOG_AVAILABLE

    def start(self, path: str):
        """
        Запускает watchdog мониторинг директории.

        Args:
            path: Путь к директории для отслеживания
        """
        if not WATCHDOG_AVAILABLE:
            logger.error(
                "watchdog не установлен. Невозможно запустить реактивный мониторинг."
            )
            return

        if self._observer is not None:
            logger.warning("Watchdog уже запущен для %s", path)
            return

        self._is_monitoring = True
        self._path = path

        event_handler = SortEventHandler(self._sort_callback, self._lock)
        self._observer = Observer()
        self._observer.schedule(event_handler, path, recursive=False)
        self._observer.start()

        logger.info(
            "Watchdog мониторинг запущен для папки: %s", path
        )

    def stop(self):
        """Останавливает watchdog мониторинг."""
        self._is_monitoring = False
        if self._observer:
            try:
                self._observer.stop()
                self._observer.join(timeout=2)
            except Exception as e:
                logger.error("Ошибка при остановке watchdog: %s", e)
            self._observer = None
            logger.info("Watchdog мониторинг остановлен.")
