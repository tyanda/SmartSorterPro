"""SmartSorterPro v4 application controller and main window.

The shell and screens live in gui.shell and gui.views. This module keeps
file-operation orchestration and the existing core-service contracts.
"""

import logging
from logging.handlers import RotatingFileHandler
from collections import deque
import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from core.path_utils import is_reparse_point
from core.sorter import sort_directory
from core.undo import undo_sorting
from core.config_loader import get_config, get_last_directory, save_last_directory
from gui.shell.application_shell import ApplicationShell
from gui.services.ui_event_dispatcher import (
    UIEvent, UIEventDispatcher, UI_EVENT_STATS,
    UI_EVENT_SORTING_DONE, UI_EVENT_UNDO_DONE,
)
from gui.views import VIEW_METADATA
from gui.views.dashboard import DashboardView
from gui.views.analysis import AnalysisView
from gui.views.sorting import SortingView
from gui.views.protection import ProtectionView
from gui.views.history import HistoryView
from gui.views.monitoring import MonitoringView
from gui.views.settings import SettingsView
from gui.theme.tokens import COLORS, WINDOW
from monitoring.poll_monitor import PollMonitor
from monitoring.watchdog_monitor import WatchdogMonitor, WATCHDOG_AVAILABLE
from utils.version import get_app_version

logger = logging.getLogger("SmartSorterPro")
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class TextHandler(logging.Handler):
    """Потокобезопасный ограниченный буфер для пакетного вывода логов в GUI."""

    def __init__(self, max_records: int = 1000):
        super().__init__()
        self._messages = deque(maxlen=max(1, int(max_records)))
        self._buffer_lock = threading.Lock()
        self._dropped_records = 0

    def emit(self, record):
        try:
            message = self.format(record)
            with self._buffer_lock:
                if len(self._messages) == self._messages.maxlen:
                    self._dropped_records += 1
                self._messages.append(message)
        except Exception:
            self.handleError(record)

    def drain(self) -> list[str]:
        """Возвращает накопленные записи; вызывается только UI-потоком."""
        with self._buffer_lock:
            messages = list(self._messages)
            self._messages.clear()
            dropped = self._dropped_records
            self._dropped_records = 0
        if dropped:
            messages.insert(
                0,
                f"[WARNING] Отброшено старых записей журнала из-за перегрузки GUI: {dropped}",
            )
        return messages


class SmartSorterApp(ctk.CTk):
    """Главное окно и координатор UI-состояния SmartSorterPro v4."""

    THEMES = ["System", "Dark", "Light"]

    def __init__(self):
        super().__init__()
        self.title(f"SmartSorterPro v{get_app_version()}")
        self.geometry(f"{WINDOW['width']}x{WINDOW['height']}")
        self.resizable(True, True)
        self.minsize(WINDOW["min_width"], WINDOW["min_height"])
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._closing = False
        self._close_poll_after_id = None
        self._close_started_at = None
        self._close_warning_shown = False
        self._shutdown_finalized = False
        self._shutdown_prompt = None
        self._shutdown_force_allowed = None
        self._watchdog_stop_locks = []
        self._watchdog_finalizers_inflight = set()
        self._watchdog_retry_state = {}

        self.sorting_in_progress = False
        self.sorting_lock = threading.Lock()
        self.cancel_event = threading.Event()
        self.current_monitor_event: threading.Event | None = None
        self._retired_monitor_locks: list = []
        self._monitor_locks_guard = threading.Lock()
        self._progress_lock = threading.Lock()
        self._pending_progress = None
        self._ui_pump_after_id = None
        self._ui_event_dispatcher = UIEventDispatcher()

        self.operation_state = "Idle"
        self.controls_state = "normal"
        self.current_theme = "Dark"
        self.last_result = None
        self.last_stats = None
        self.last_status_text = "Папка не выбрана. Выберите рабочий каталог, чтобы начать."
        self._monitor_path = ""
        self._monitor_mode = ""
        self._use_watchdog = False

        self.poll_monitor = None
        self.watchdog_monitor = None

        self.shell = ApplicationShell(self, self.navigate, get_app_version())
        self.shell.grid(row=0, column=0, sticky="nsew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        host = self.shell.view_host
        self.views = {
            "dashboard": DashboardView(host, self),
            "analysis": AnalysisView(host, self),
            "sorting": SortingView(host, self),
            "protection": ProtectionView(host, self),
            "history": HistoryView(host, self),
            "monitoring": MonitoringView(host, self),
            "settings": SettingsView(host, self),
        }
        for view in self.views.values():
            view.grid(row=0, column=0, sticky="nsew")
            view.grid_remove()

        self.navigate("dashboard")
        self._setup_drag_drop()
        self._setup_logging()

        last_dir = get_last_directory()
        if last_dir:
            self.entry_path.insert(0, last_dir)
            logger.info("Восстановлен последний путь: %s", last_dir)

        self.refresh_views()
        logger.info("SmartSorterPro v4 запущен")
        self._ui_pump_after_id = self.after(50, self._drain_ui_updates)

    @property
    def selected_path(self) -> str:
        try:
            return self.entry_path.get().strip()
        except (AttributeError, tk.TclError):
            return ""

    @property
    def selected_path_display(self) -> str:
        return self.selected_path or "Рабочая папка не выбрана"

    @property
    def is_selected_path_valid(self) -> bool:
        path = self.selected_path
        return bool(path and os.path.isdir(path) and not is_reparse_point(path))

    @property
    def is_monitoring(self) -> bool:
        poll_monitor = getattr(self, "poll_monitor", None)
        watchdog_monitor = getattr(self, "watchdog_monitor", None)
        return bool(
            (poll_monitor and poll_monitor.is_monitoring)
            or (watchdog_monitor and watchdog_monitor.is_monitoring)
        )

    @property
    def monitor_mode_text(self) -> str:
        watchdog_monitor = getattr(self, "watchdog_monitor", None)
        poll_monitor = getattr(self, "poll_monitor", None)
        if watchdog_monitor and watchdog_monitor.is_monitoring:
            return "Watchdog"
        if poll_monitor and poll_monitor.is_monitoring:
            return "Polling"
        return "не выбран"

    @property
    def monitor_status_text(self) -> str:
        return f"Активен · {self.monitor_mode_text}" if self.is_monitoring else "Остановлен"

    @property
    def monitor_detail_text(self) -> str:
        if self.is_monitoring:
            return f"Наблюдаемая папка: {self._monitor_path or self.selected_path_display}"
        if not self.is_selected_path_valid:
            return "Выберите существующую обычную папку для запуска мониторинга."
        config = self.get_config().get("monitoring", {})
        configured = "Watchdog" if config.get("use_watchdog", False) else "Polling"
        if configured == "Watchdog" and not WATCHDOG_AVAILABLE:
            configured = "Polling (Watchdog недоступен)"
        return f"Готов к запуску · настроенный режим: {configured}"

    @property
    def operation_status_text(self) -> str:
        labels = {
            "Idle": "Готово к запуску",
            "Scanning": "Выполняется предварительный анализ…",
            "PreviewReady": "Предварительный анализ завершён",
            "Sorting": "Выполняется сортировка…",
            "Cancelling": "Отправлен запрос отмены…",
            "UndoRunning": "Выполняется восстановление файлов…",
            "Completed": "Операция завершена",
            "Cancelled": "Операция отменена",
            "PartiallyCompleted": "Операция завершена частично",
            "Failed": "Операция завершилась с ошибкой",
        }
        return labels.get(self.operation_state, self.operation_state)

    def get_config(self) -> dict:
        """Return the active validated application configuration."""
        return get_config()

    def navigate(self, view_id: str) -> None:
        metadata = {item[0]: item for item in VIEW_METADATA}
        if view_id not in self.views or view_id not in metadata:
            raise KeyError(f"Unknown SmartSorterPro view: {view_id}")
        _key, _label, title, description = metadata[view_id]
        for key, view in self.views.items():
            if key == view_id:
                view.grid()
                view.tkraise()
            else:
                view.grid_remove()
        self.shell.set_page(view_id, title, description)
        self.active_view = view_id
        self.views[view_id].refresh()
        self._refresh_header_status()

    def _refresh_header_status(self):
        if self.sorting_in_progress:
            self.shell.header.set_status("ОПЕРАЦИЯ", COLORS["warning"])
        elif self.is_monitoring:
            self.shell.header.set_status("МОНИТОРИНГ", COLORS["success"])
        else:
            self.shell.header.set_status("ГОТОВО")

    def refresh_views(self) -> None:
        for key, view in self.views.items():
            try:
                view.refresh()
            except Exception:
                logger.exception("Не удалось обновить экран %s", key)
        self._refresh_header_status()

    def on_path_changed(self) -> None:
        self.refresh_views()

    def change_theme(self, new_theme: str):
        if new_theme not in self.THEMES:
            logger.warning("Игнорируется неизвестный режим темы: %s", new_theme)
            return
        self.current_theme = new_theme
        ctk.set_appearance_mode(new_theme)
        logger.info("Тема изменена: %s", new_theme)
        self.refresh_views()

    def select_folder(self):
        """Открывает диалог выбора рабочей папки."""
        if self.sorting_in_progress or self.is_monitoring:
            logger.warning("Нельзя менять рабочую папку во время операции или мониторинга")
            return
        folder_selected = filedialog.askdirectory()
        if folder_selected:
            self.entry_path.delete(0, tk.END)
            self.entry_path.insert(0, folder_selected)
            save_last_directory(folder_selected)
            logger.info("Выбрана рабочая директория: %s", folder_selected)
            self.refresh_views()

    def set_gui_state(self, state: str):
        """Сохраняет состояние доступности операций и обновляет экраны."""
        self.controls_state = state
        self.refresh_views()

    def update_stats(self, files: int = 0, duplicates: int = 0, errors: int = 0, speed: float = 0):
        """Обновляет только подтверждённые измерения текущего прохода."""
        self.last_stats = {
            "files": files, "duplicates": duplicates, "errors": errors, "speed": speed,
        }
        labels = getattr(self, "stats_labels", {})
        values = {
            "files": str(files),
            "duplicates": str(duplicates),
            "errors": str(errors),
            "speed": f"{speed:.1f} /с",
        }
        for key, value in values.items():
            label = labels.get(key)
            if label is not None:
                label.configure(text=value)

    def _try_acquire_sort_lock(self) -> bool:
        if not self.sorting_lock.acquire(blocking=False):
            logger.warning("Другая операция уже выполняется. Дождитесь завершения.")
            messagebox.showwarning("Внимание", "Другая операция уже выполняется. Дождитесь завершения.")
            return False
        self.sorting_in_progress = True
        return True

    def _release_sort_lock(self):
        self.sorting_in_progress = False
        if self.sorting_lock.locked():
            self.sorting_lock.release()

    def _start_worker(self, target, args) -> bool:
        """Starts a non-daemon worker and restores state if startup fails."""
        worker = threading.Thread(target=target, args=args, daemon=False)
        try:
            worker.start()
            return True
        except Exception as exc:
            logger.exception("Не удалось запустить фоновую операцию")
            self._release_sort_lock()
            self.operation_state = "Failed"
            self.last_status_text = f"Не удалось запустить операцию: {exc}"
            if not self._closing:
                self.progress_bar.stop()
                self.progress_bar.set(0.0)
                self.set_gui_state("normal")
                messagebox.showerror("Ошибка запуска", self.last_status_text)
            else:
                self._finish_close_when_idle()
            return False

    def _validate_operation_path(self) -> str | None:
        path = self.selected_path
        if not path or not os.path.isdir(path) or is_reparse_point(path):
            messagebox.showwarning(
                "Внимание", "Выберите существующую обычную папку без symlink/reparse point."
            )
            return None
        return path

    def start_sorting_thread(self):
        path = self._validate_operation_path()
        if path is None or not self._try_acquire_sort_lock():
            return
        self.cancel_event.clear()
        self.operation_state = "Sorting"
        self.last_status_text = "Сортировка выполняется. Файлы перемещаются по правилам конфигурации."
        self.set_gui_state("disabled")
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        save_last_directory(path)
        self._start_worker(self._run_sorting, (path, False))

    def start_analysis_thread(self):
        path = self._validate_operation_path()
        if path is None or not self._try_acquire_sort_lock():
            return
        self.cancel_event.clear()
        self.operation_state = "Scanning"
        self.last_status_text = "Предварительный анализ выполняется. Файлы не перемещаются."
        self.set_gui_state("disabled")
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        save_last_directory(path)
        self._start_worker(self._run_sorting, (path, True))

    def cancel_sorting(self):
        if (
            not self.sorting_in_progress
            or self.operation_state not in {"Sorting", "Scanning"}
        ):
            return
        self.cancel_event.set()
        self.operation_state = "Cancelling"
        self.last_status_text = "Запрос отмены отправлен. Операция завершится после безопасной точки остановки."
        logger.info("Отмена операции запрошена пользователем.")
        self.refresh_views()

    def _run_sorting(self, path: str, dry_run: bool):
        try:
            start_time = time.perf_counter()
            try:
                with os.scandir(path) as entries:
                    files_found = sum(
                        1 for entry in entries
                        if entry.is_file(follow_symlinks=False)
                        and not is_reparse_point(entry.path, entry.stat(follow_symlinks=False))
                    )
            except OSError as scan_error:
                logger.warning("Не удалось подсчитать файлы перед сортировкой: %s", scan_error)
                files_found = 0

            def update_progress(value):
                self._queue_progress_update(value)

            moved, errors, skipped, duplicates = sort_directory(
                path, silent=False, dry_run=dry_run,
                progress_callback=update_progress, cancel_flag=self.cancel_event,
            )
            elapsed = max(time.perf_counter() - start_time, 0.001)
            speed = files_found / elapsed
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_STATS, (files_found, duplicates, errors, speed))
            )
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_SORTING_DONE, (moved, errors, skipped, duplicates, dry_run))
            )
        except Exception:
            logger.exception("Критическая ошибка при обработке папки")
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_SORTING_DONE, (0, 1, 0, 0, dry_run))
            )

    def _sorting_done(self, moved: int, errors: int, skipped: int, duplicates: int, dry_run: bool):
        self._release_sort_lock()
        if self._closing:
            self._finish_close_when_idle()
            return

        cancelled = self.cancel_event.is_set()
        self.last_result = {
            "moved": moved, "errors": errors, "skipped": skipped,
            "duplicates": duplicates, "dry_run": dry_run, "cancelled": cancelled,
        }
        self.progress_bar.stop()
        self.progress_bar.set(1.0)
        if dry_run and not cancelled:
            self.operation_state = "PreviewReady"
            self.last_status_text = (
                f"Анализ завершён: к перемещению {moved}, дубликатов {duplicates}, "
                f"пропущено {skipped}, ошибок {errors}."
            )
        elif cancelled:
            self.operation_state = "Cancelled"
            self.last_status_text = (
                f"Операция отменена. Выполнено/перемещено: {moved}; "
                f"дубликатов: {duplicates}; ошибок: {errors}; пропущено: {skipped}."
            )
        elif errors and moved:
            self.operation_state = "PartiallyCompleted"
            self.last_status_text = (
                f"Частичное завершение: перемещено {moved}, ошибок {errors}, "
                f"дубликатов {duplicates}, пропущено {skipped}."
            )
        elif errors:
            self.operation_state = "Failed"
            self.last_status_text = f"Операция завершилась с ошибками: {errors}."
        else:
            self.operation_state = "Completed"
            self.last_status_text = (
                f"Сортировка завершена: перемещено {moved}, дубликатов в карантине {duplicates}, "
                f"пропущено {skipped}."
            )
        logger.info(self.last_status_text)
        self.set_gui_state("normal")

    def start_undo_thread(self):
        path = self._validate_operation_path()
        if path is None:
            return
        log_path = os.path.join(path, "sort_log.json")
        if not os.path.exists(log_path):
            messagebox.showinfo("Информация", "Журнал восстановления sort_log.json не найден. Откат невозможен.")
            return
        if not messagebox.askyesno(
            "Подтверждение отката", "Вернуть файлы на исходные места согласно текущему журналу?"
        ):
            return
        if not self._try_acquire_sort_lock():
            return
        self.operation_state = "UndoRunning"
        self.last_status_text = "Восстановление файлов выполняется."
        self.set_gui_state("disabled")
        self.progress_bar.stop()
        self.progress_bar.configure(mode="indeterminate")
        self.progress_bar.start()
        self._start_worker(self._run_undo, (path,))

    def _run_undo(self, path: str):
        try:
            restored, errors = undo_sorting(path)
            self._ui_event_dispatcher.publish(UIEvent(UI_EVENT_UNDO_DONE, (restored, errors)))
        except Exception:
            logger.exception("Критическая ошибка при восстановлении файлов")
            self._ui_event_dispatcher.publish(UIEvent(UI_EVENT_UNDO_DONE, (0, 1)))

    def _undo_done(self, restored: int, errors: int):
        self._release_sort_lock()
        if self._closing:
            self._finish_close_when_idle()
            return
        self.progress_bar.stop()
        self.progress_bar.set(0.0)
        self.last_result = {"restored": restored, "errors": errors, "dry_run": False}
        if errors:
            self.operation_state = "PartiallyCompleted" if restored else "Failed"
            self.last_status_text = f"Undo: восстановлено {restored}, ошибок {errors}. Проверьте журнал."
        elif restored:
            self.operation_state = "Completed"
            self.last_status_text = f"Undo завершён: восстановлено {restored} файлов."
        else:
            self.operation_state = "Completed"
            self.last_status_text = "В журнале не осталось файлов, доступных для восстановления."
        logger.info(self.last_status_text)
        self.set_gui_state("normal")

    def _remember_monitor_lock(self, monitor) -> None:
        """Retain a generation's lock while its callback may still be running."""
        lock = monitor._lock
        with self._monitor_locks_guard:
            if all(existing is not lock for existing in self._retired_monitor_locks):
                self._retired_monitor_locks.append(lock)

    def _prune_retired_monitor_locks(self) -> None:
        """Drop stopped generations only after their callbacks release the lock."""
        with self._monitor_locks_guard:
            self._retired_monitor_locks[:] = [
                lock for lock in self._retired_monitor_locks if lock.locked()
            ]
            if hasattr(self, "_watchdog_stop_locks"):
                self._watchdog_stop_locks[:] = [
                    lock for lock in self._watchdog_stop_locks if lock.locked()
                ]

    def _launch_watchdog_finalizer(self, monitor, stop_lock) -> bool:
        """Start at most one finalizer worker for a Watchdog generation."""
        inflight = getattr(self, "_watchdog_finalizers_inflight", None)
        if inflight is None:
            inflight = set()
            self._watchdog_finalizers_inflight = inflight
        if stop_lock in inflight:
            return True
        inflight.add(stop_lock)

        def finalize_watchdog():
            completed = False
            try:
                completed = monitor.stop(wait=True) is not False
            except Exception:
                try:
                    logger.exception("Ошибка финализации Watchdog")
                except Exception:
                    pass
            finally:
                inflight.discard(stop_lock)

            if not completed:
                state = getattr(self, "_watchdog_retry_state", {})
                attempts, _retry_at = state.get(stop_lock, (0, 0.0))
                attempts += 1
                delay = min(self.WATCHDOG_RETRY_MAX_SECONDS, 2 ** min(attempts, 5))
                state[stop_lock] = (attempts, time.monotonic() + delay)
                self._watchdog_retry_state = state
                with self._monitor_locks_guard:
                    pending = getattr(self, "_pending_watchdog_stops", [])
                    if not any(item[1] is stop_lock for item in pending):
                        pending.append((monitor, stop_lock))
                    self._pending_watchdog_stops = pending
                try:
                    logger.warning(
                        "Watchdog не подтвердил остановку; следующая попытка через %s с.",
                        delay,
                    )
                except Exception:
                    pass
                return

            getattr(self, "_watchdog_retry_state", {}).pop(stop_lock, None)
            self._prune_retired_monitor_locks()
            if stop_lock.locked():
                stop_lock.release()

        worker = threading.Thread(
            target=finalize_watchdog,
            daemon=True,
            name="watchdog-stop-worker",
        )
        try:
            worker.start()
        except Exception:
            inflight.discard(stop_lock)
            try:
                logger.exception("Не удалось запустить фоновую финализацию Watchdog")
            except Exception:
                pass
            return False
        return True

    def _start_watchdog_finalizer(self, monitor) -> bool:
        """Finalize a requested Watchdog stop on a worker, never on Tk."""
        stop_lock = threading.Lock()
        stop_lock.acquire()
        with self._monitor_locks_guard:
            self._retired_monitor_locks.append(stop_lock)
            stop_locks = getattr(self, "_watchdog_stop_locks", [])
            stop_locks.append(stop_lock)
            self._watchdog_stop_locks = stop_locks

        if self._launch_watchdog_finalizer(monitor, stop_lock):
            return True

        # Do not fall back to observer.stop() on the Tk thread. Keep the stop
        # lock acquired so shutdown cannot destroy the window prematurely.
        with self._monitor_locks_guard:
            pending = getattr(self, "_pending_watchdog_stops", [])
            pending.append((monitor, stop_lock))
            self._pending_watchdog_stops = pending
        return False

    def _retry_pending_watchdog_stops(self) -> None:
        """Retry only due finalizers, with one in-flight worker and capped backoff."""
        now = time.monotonic()
        inflight = getattr(self, "_watchdog_finalizers_inflight", set())
        retry_state = getattr(self, "_watchdog_retry_state", {})
        with self._monitor_locks_guard:
            pending = list(getattr(self, "_pending_watchdog_stops", []))

        for monitor, stop_lock in pending:
            if not stop_lock.locked() or stop_lock in inflight:
                continue
            attempts, retry_at = retry_state.get(stop_lock, (0, 0.0))
            if now < retry_at:
                continue
            with self._monitor_locks_guard:
                self._pending_watchdog_stops = [
                    item for item in self._pending_watchdog_stops
                    if item[1] is not stop_lock
                ]
            if not self._launch_watchdog_finalizer(monitor, stop_lock):
                attempts += 1
                delay = min(self.WATCHDOG_RETRY_MAX_SECONDS, 2 ** min(attempts, 5))
                retry_state[stop_lock] = (attempts, now + delay)
                with self._monitor_locks_guard:
                    current = getattr(self, "_pending_watchdog_stops", [])
                    if not any(item[1] is stop_lock for item in current):
                        current.append((monitor, stop_lock))
                    self._pending_watchdog_stops = current
        self._watchdog_retry_state = retry_state

    def _stop_monitoring(self) -> None:
        """Cancel the active generation and stop it without blocking the Tk thread."""
        event = self.current_monitor_event
        if event is not None:
            event.set()
        self.current_monitor_event = None

        use_watchdog = self._use_watchdog
        monitor = self.watchdog_monitor if use_watchdog else self.poll_monitor
        self.poll_monitor = None
        self.watchdog_monitor = None

        try:
            if monitor is not None and use_watchdog:
                # request_stop only closes the handler gate and cancels debounce
                # timers. Observer.stop() is deferred to the background worker.
                monitor.request_stop()
                self._start_watchdog_finalizer(monitor)
            elif monitor is not None:
                monitor.stop()
        except Exception:
            logger.exception("Ошибка остановки автоматического мониторинга")
        finally:
            self._monitor_path = ""
            self._monitor_mode = ""
            self._use_watchdog = False
            self._prune_retired_monitor_locks()

    def toggle_monitoring(self):
        """Start or stop one isolated monitor generation."""
        if self.is_monitoring:
            self._stop_monitoring()
            logger.info("Автоматический мониторинг остановлен.")
            self.refresh_views()
            return

        if getattr(self, "_closing", False):
            return
        path = self._validate_operation_path()
        if path is None:
            return
        if self.sorting_in_progress:
            messagebox.showwarning("Операция занята", "Дождитесь завершения текущей операции.")
            return

        event = threading.Event()

        def callback_with_event(callback_path: str, run_event=event):
            self._auto_sort_callback(callback_path, run_event)

        monitor = None
        try:
            config = self.get_config()
            monitoring = config.get("monitoring", {})
            use_watchdog = bool(monitoring.get("use_watchdog", False))

            if use_watchdog and WATCHDOG_AVAILABLE:
                monitor = WatchdogMonitor(callback_with_event)
                self.watchdog_monitor = monitor
                self.poll_monitor = None
                self._use_watchdog = True
                self._monitor_mode = "Watchdog"
            else:
                monitor = PollMonitor(callback_with_event)
                monitor.set_scheduler(self.after)
                self.poll_monitor = monitor
                self.watchdog_monitor = None
                self._use_watchdog = False
                self._monitor_mode = "Polling"

            self.current_monitor_event = event
            self._monitor_path = path
            self._remember_monitor_lock(monitor)

            if self._use_watchdog:
                monitor.start(path)
            else:
                interval = monitoring.get("poll_interval_ms", 5000)
                monitor.start(path, interval)

            logger.info("Мониторинг запущен: %s (%s)", path, self._monitor_mode)
        except Exception as exc:
            event.set()
            if monitor is not None:
                try:
                    if self._use_watchdog:
                        # Close the handler gate on Tk, then finalize Observer
                        # asynchronously even when startup raised.
                        monitor.request_stop()
                        self._start_watchdog_finalizer(monitor)
                    else:
                        monitor.stop()
                except Exception:
                    logger.exception("Ошибка очистки неудачного запуска мониторинга")
            self.current_monitor_event = None
            self.poll_monitor = None
            self.watchdog_monitor = None
            self._monitor_path = ""
            self._monitor_mode = ""
            self._use_watchdog = False
            self._prune_retired_monitor_locks()
            logger.exception("Не удалось изменить состояние мониторинга")
            messagebox.showerror("Ошибка мониторинга", str(exc))
        self.refresh_views()

    def _auto_sort_callback(self, path: str, cancel_event: threading.Event):
        """Run auto-sort with the cancellation token captured by its monitor generation."""
        if cancel_event is None:
            logger.warning("Автоматическая сортировка пропущена: отсутствует cancellation Event")
            return
        try:
            sort_directory(path, silent=True, dry_run=False, cancel_flag=cancel_event)
        except Exception:
            logger.exception("Ошибка автоматической сортировки")

    def _setup_drag_drop(self):
        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD
            TkinterDnD._require(self)
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
            logger.info("Drag & Drop включён")
        except (ImportError, RuntimeError, tk.TclError, AttributeError) as exc:
            logger.info("Drag & Drop недоступен; используйте кнопку «Обзор»: %s", exc)

    def _on_drop(self, event):
        if self.sorting_in_progress or self.is_monitoring:
            logger.warning("Перетаскивание папки недоступно во время операции или мониторинга")
            return
        try:
            dropped_paths = self.tk.splitlist(event.data)
            if len(dropped_paths) != 1 or not os.path.isdir(dropped_paths[0]):
                logger.warning("Перетащите в окно одну существующую папку")
                return
            folder_path = os.path.abspath(dropped_paths[0])
            if is_reparse_point(folder_path):
                logger.warning("Папка symlink/reparse point не может быть рабочим корнем")
                return
            self.entry_path.configure(state="normal")
            self.entry_path.delete(0, tk.END)
            self.entry_path.insert(0, folder_path)
            save_last_directory(folder_path)
            logger.info("Папка перетащена: %s", folder_path)
            self.refresh_views()
        except (tk.TclError, OSError, TypeError):
            logger.exception("Ошибка Drag & Drop")

    def _setup_logging(self):
        logger.setLevel(logging.INFO)
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        self.log_handler = TextHandler(max_records=1000)
        self.log_handler.setLevel(logging.INFO)
        self.log_handler.setFormatter(formatter)
        logger.addHandler(self.log_handler)

        # Keep a durable diagnostic sink independent of the GUI's in-memory
        # buffer. This preserves final monitor/shutdown warnings after the
        # window and its widgets have been destroyed.
        self.file_log_handler = None
        app_data = os.environ.get("APPDATA") or os.path.expanduser("~")
        log_dir = os.path.join(app_data, "SmartSorterPro", "logs")
        try:
            os.makedirs(log_dir, exist_ok=True)
            file_handler = RotatingFileHandler(
                os.path.join(log_dir, "app.log"),
                maxBytes=1_000_000,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setLevel(logging.INFO)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
            self.file_log_handler = file_handler
        except OSError:
            # Logging must not prevent the application from starting if the
            # user's profile directory is unavailable or read-only.
            logger.exception("Не удалось включить файловый журнал приложения")

    def _append_log_batch(self, messages: list[str]):
        if messages:
            self.views["sorting"].append_messages(messages)

    def _queue_progress_update(self, value: float):
        try:
            progress = max(0.0, min(1.0, float(value)))
        except (TypeError, ValueError):
            return
        with self._progress_lock:
            self._pending_progress = progress

    def _drain_ui_updates(self):
        """Updates widgets and dispatches worker events on the Tk main thread."""
        self._ui_pump_after_id = None
        if self._closing:
            return
        try:
            messages = self.log_handler.drain()
            if messages:
                self._append_log_batch(messages)
            with self._progress_lock:
                progress = self._pending_progress
                self._pending_progress = None
            if progress is not None:
                self.progress_bar.set(progress)
            self._dispatch_ui_events()
        except tk.TclError:
            return
        if not self._closing:
            try:
                self._ui_pump_after_id = self.after(50, self._drain_ui_updates)
            except tk.TclError:
                self._ui_pump_after_id = None

    def _dispatch_ui_events(self, *, closing: bool = False):
        dispatcher = getattr(self, "_ui_event_dispatcher", None)
        if dispatcher is None:
            return
        for event in dispatcher.drain():
            if closing or self._closing:
                if event.name in (UI_EVENT_SORTING_DONE, UI_EVENT_UNDO_DONE):
                    self._release_sort_lock()
                continue
            try:
                if event.name == UI_EVENT_STATS:
                    self.update_stats(*event.args)
                elif event.name == UI_EVENT_SORTING_DONE:
                    self._sorting_done(*event.args)
                elif event.name == UI_EVENT_UNDO_DONE:
                    self._undo_done(*event.args)
                else:
                    logger.warning("Неизвестное UI-событие: %s", event.name)
            except Exception:
                logger.exception("Ошибка обработки UI-события: %s", event.name)

    SHUTDOWN_DEADLINE_SECONDS = 30
    WATCHDOG_RETRY_MAX_SECONDS = 30

    def _schedule_close_poll(self, delay_ms: int = 100) -> None:
        """Maintain one Tk callback while shutdown is waiting."""
        if getattr(self, "_shutdown_finalized", False):
            return
        if getattr(self, "_close_poll_after_id", None) is not None:
            return
        try:
            self._close_poll_after_id = self.after(delay_ms, self._run_close_poll)
        except tk.TclError:
            self._close_poll_after_id = None
            self._log_shutdown_error("Не удалось запланировать проверку завершения приложения")

    def _log_shutdown_error(self, message: str) -> None:
        try:
            logger.exception(message)
        except Exception:
            # A broken logging handler must never interrupt the shutdown state machine.
            pass

    def _run_close_poll(self) -> None:
        self._close_poll_after_id = None
        self._finish_close_when_idle()

    def _on_close(self):
        """Begin shutdown once; repeated WM_DELETE_WINDOW events are ignored."""
        if getattr(self, "_closing", False) or getattr(self, "_shutdown_finalized", False):
            return
        self._closing = True
        self._close_started_at = time.monotonic()
        try:
            if self._ui_pump_after_id is not None:
                try:
                    self.after_cancel(self._ui_pump_after_id)
                except tk.TclError:
                    pass
                self._ui_pump_after_id = None
            self.cancel_event.set()
            self._stop_monitoring()
        except Exception:
            self._log_shutdown_error("Ошибка при запуске процедуры завершения")
        finally:
            self._finish_close_when_idle()

    def _shutdown_locks(self):
        """Return (operation_busy, callback_busy, finalizer_busy) without conflating them."""
        operation_lock = getattr(self, "sorting_lock", None)
        operation_busy = bool(operation_lock is not None and operation_lock.locked())

        guard = getattr(self, "_monitor_locks_guard", None)
        if guard is not None:
            with guard:
                retired = list(getattr(self, "_retired_monitor_locks", ()))
        else:
            retired = list(getattr(self, "_retired_monitor_locks", ()))

        finalizer_locks = list(getattr(self, "_watchdog_stop_locks", ()))
        callback_locks = [
            lock for lock in retired
            if all(lock is not finalizer for finalizer in finalizer_locks)
        ]
        for name in ("poll_monitor", "watchdog_monitor"):
            monitor = getattr(self, name, None)
            lock = getattr(monitor, "_lock", None)
            if lock is not None and all(lock is not item for item in callback_locks):
                callback_locks.append(lock)

        callback_busy = any(lock.locked() for lock in callback_locks)
        finalizer_busy = any(lock.locked() for lock in finalizer_locks)
        return operation_busy, callback_busy, finalizer_busy

    def _show_shutdown_timeout(self, *, force_allowed: bool) -> None:
        """Show a non-modal shutdown prompt; never enter a nested Tk message loop."""
        if getattr(self, "_shutdown_prompt", None) is not None:
            try:
                if self._shutdown_prompt.winfo_exists():
                    if self._shutdown_force_allowed == force_allowed:
                        return
                    self._shutdown_prompt.destroy()
            except tk.TclError:
                pass
            self._shutdown_prompt = None

        try:
            prompt = ctk.CTkToplevel(self)
            self._shutdown_force_allowed = force_allowed
            self._shutdown_prompt = prompt
            prompt.title("Завершение SmartSorterPro")
            prompt.geometry("470x190")
            prompt.resizable(False, False)
            prompt.transient(self)
            text = (
                "Watchdog не завершился в отведённое время.\n"
                "Можно продолжить ожидание. Принудительный выход допустим,\n"
                "только если сортировка и callbacks уже не работают."
                if force_allowed else
                "Фоновая файловая операция или callback ещё выполняется.\n"
                "Принудительный выход отключён, чтобы не прервать работу с файлами.\n"
                "Приложение продолжит проверять завершение."
            )
            ctk.CTkLabel(prompt, text=text, justify="left", wraplength=420).pack(
                padx=18, pady=(18, 12), fill="x"
            )
            actions = ctk.CTkFrame(prompt, fg_color="transparent")
            actions.pack(padx=18, pady=(0, 16), fill="x")

            def close_prompt():
                try:
                    prompt.destroy()
                except tk.TclError:
                    pass
                self._shutdown_prompt = None

            ctk.CTkButton(
                actions, text="Продолжить ожидание", command=close_prompt
            ).pack(side="left", padx=(0, 8))
            if force_allowed:
                ctk.CTkButton(
                    actions,
                    text="Выйти без Watchdog",
                    fg_color="#8A3434",
                    hover_color="#702929",
                    command=lambda: (close_prompt(), self._force_close_after_timeout()),
                ).pack(side="right")
        except Exception:
            self._log_shutdown_error("Не удалось показать неблокирующее окно завершения")
            self._shutdown_prompt = None

    def _force_close_after_timeout(self) -> None:
        """Close only when no non-daemon file operation or monitor callback is active."""
        operation_busy, callback_busy, _finalizer_busy = self._shutdown_locks()
        if operation_busy or callback_busy:
            self._show_shutdown_timeout(force_allowed=False)
            self._schedule_close_poll(1000)
            return
        try:
            logger.warning(
                "Принудительное завершение UI: зависший Watchdog оставлен daemon-потоком; "
                "активных файловых операций и monitor callbacks нет."
            )
        except Exception:
            pass
        self._finalize_shutdown()

    def _finish_close_when_idle(self):
        """Advance shutdown state; every failure is contained and destroy is idempotent."""
        if getattr(self, "_shutdown_finalized", False):
            return
        try:
            event = getattr(self, "current_monitor_event", None)
            if event is not None:
                event.set()

            dispatcher = getattr(self, "_ui_event_dispatcher", None)
            if dispatcher is not None:
                try:
                    self._dispatch_ui_events(closing=True)
                except Exception:
                    self._log_shutdown_error("Не удалось обработать очередь UI при завершении")

            retry_pending = getattr(self, "_retry_pending_watchdog_stops", None)
            if callable(retry_pending):
                try:
                    retry_pending()
                except Exception:
                    self._log_shutdown_error("Ошибка повторной остановки Watchdog")

            operation_busy, callback_busy, finalizer_busy = self._shutdown_locks()
            if operation_busy or callback_busy or finalizer_busy:
                started = getattr(self, "_close_started_at", None)
                elapsed = time.monotonic() - started if started is not None else 0
                if elapsed >= self.SHUTDOWN_DEADLINE_SECONDS:
                    self._close_warning_shown = True
                    self._show_shutdown_timeout(
                        force_allowed=not operation_busy and not callback_busy
                    )
                self._schedule_close_poll(1000 if elapsed >= 10 else 100)
                return

            prune = getattr(self, "_prune_retired_monitor_locks", None)
            if callable(prune):
                prune()
        except Exception:
            self._log_shutdown_error("Непредвиденная ошибка в процедуре ожидания завершения")
            self._schedule_close_poll(1000)
            return

        self._finalize_shutdown()

    def _finalize_shutdown(self) -> None:
        """Detach handlers first, then best-effort cleanup, and destroy exactly once."""
        if getattr(self, "_shutdown_finalized", False):
            return
        self._shutdown_finalized = True

        dispatcher = getattr(self, "_ui_event_dispatcher", None)
        handlers = [
            getattr(self, "log_handler", None),
            getattr(self, "file_log_handler", None),
        ]
        handlers = [handler for handler in handlers if handler is not None]

        # Detach first. A failing handler must not receive its own cleanup error.
        for handler in handlers:
            try:
                logger.removeHandler(handler)
            except Exception:
                pass

        try:
            gui_handler = getattr(self, "log_handler", None)
            if gui_handler is not None:
                try:
                    messages = gui_handler.drain()
                    if messages:
                        self._append_log_batch(messages)
                except Exception:
                    pass
                try:
                    gui_handler.close()
                except Exception:
                    pass
                self.log_handler = None

            file_handler = getattr(self, "file_log_handler", None)
            if file_handler is not None:
                try:
                    file_handler.flush()
                except Exception:
                    pass
                try:
                    file_handler.close()
                except Exception:
                    pass
                self.file_log_handler = None

            if dispatcher is not None:
                try:
                    dispatcher.close()
                except Exception:
                    pass
        finally:
            try:
                self.destroy()
            except tk.TclError:
                pass
            except Exception:
                # The root may already have been destroyed by the window manager.
                pass
