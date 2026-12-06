"""
Мониторинг директории через polling с защитой от гонок.

Использует threading.Lock() с blocking=False для предотвращения
запуска нескольких потоков сортировки одновременно.
"""

import threading
import logging
from typing import Callable, Optional

logger = logging.getLogger("SmartSorterPro")


class PollMonitor:
    """
    Мониторинг директории через периодическую проверку (polling).

    Безопасен для многопоточного использования — использует Lock
    для предотвращения гонок, когда сортировка занимает больше времени,
    чем интервал опроса.
    """

    def __init__(self, sort_callback: Callable[[str], None]):
        """
        Args:
            sort_callback: Функция, вызываемая для сортировки.
                           Принимает путь к директории.
        """
        self._sort_callback = sort_callback
        self._lock = threading.Lock()
        self._is_monitoring = False
        self._monitor_job: Optional[str] = None
        self._after_func: Optional[Callable] = None  # Функция для планирования (self.after из tkinter)

    def set_scheduler(self, after_func: Callable):
        """
        Устанавливает функцию планировщика (например, root.after из tkinter).

        Args:
            after_func: Функция, принимающая (ms, callback)
        """
        self._after_func = after_func

    @property
    def is_monitoring(self) -> bool:
        return self._is_monitoring

    def start(self, path: str, interval_ms: int = 5000):
        """
        Запускает мониторинг директории.

        Args:
            path: Путь к директории для отслеживания
            interval_ms: Интервал проверки в миллисекундах
        """
        self._is_monitoring = True
        self._path = path
        self._interval_ms = interval_ms
        logger.info(
            "Запущено автоматическое слежение за папкой: %s (интервал: %d мс)",
            path,
            interval_ms,
        )
        self._run_loop()

    def stop(self):
        """Останавливает мониторинг."""
        self._is_monitoring = False
        if self._monitor_job and self._after_func:
            try:
                self._after_func(0, lambda: None)  # Отменяем через tkinter
            except Exception:
                pass
            self._monitor_job = None
        logger.info("Автоматическое слежение остановлено.")

    def _run_loop(self):
        """Внутренний цикл мониторинга."""
        if not self._is_monitoring:
            return

        # Запускаем сортировку в фоновом потоке
        thread = threading.Thread(
            target=self._try_sort,
            args=(self._path,),
            daemon=True,
        )
        thread.start()

        # Планируем следующую проверку
        if self._after_func:
            self._monitor_job = self._after_func(
                self._interval_ms,
                self._run_loop,
            )

    def _try_sort(self, path: str):
        """
        Пытается запустить сортировку с блокировкой.

        Если сортировка уже выполняется (lock занят) — пропускает.
        """
        if not self._lock.acquire(blocking=False):
            logger.debug("Авто-слежение: сортировка уже выполняется, пропускаем")
            return

        try:
            logger.debug("Авто-слежение: запуск сортировки для %s", path)
            self._sort_callback(path)
        except Exception as e:
            logger.error("Ошибка в цикле авто-слежения: %s", e)
        finally:
            self._lock.release()
