"""SmartSorterPro v4 application controller and main window.

The shell and screens live in gui.shell and gui.views. This module keeps
file-operation orchestration and the existing core-service contracts.
"""

import logging
import copy
from collections import deque
import os
import threading
import time
import tkinter as tk
import uuid
from tkinter import filedialog, messagebox

import customtkinter as ctk

from core.path_utils import is_reparse_point
from core.sorter import sort_directory
from core.operation_history import append_operation_record, create_history_record
from core.sort_plan import build_sort_plan, PlanSummary, PreviewItem, SortPlan
from core.undo import undo_sorting
from core.config_loader import (
    get_config, get_last_directory, reload_config, save_config, save_last_directory,
)
from gui.shell.application_shell import ApplicationShell
from gui.services.ui_event_dispatcher import (
    UIEvent, UIEventDispatcher, OperationProgress, UI_EVENT_STATS,
    UI_EVENT_SORTING_DONE, UI_EVENT_UNDO_DONE,
    UI_EVENT_ANALYSIS_DONE, UI_EVENT_OPERATION_PROGRESS,
    UI_EVENT_MONITOR_TRANSITION_DONE,
)
from gui.views import VIEW_METADATA
from gui.views.dashboard import DashboardView
from gui.views.analysis import AnalysisView
from gui.views.sorting import SortingView
from gui.views.protection import ProtectionView
from gui.views.history import HistoryView
from gui.views.recovery import RecoveryView
from gui.views.monitoring import MonitoringView
from gui.views.settings import SettingsView
from gui.theme.tokens import COLORS, WINDOW
from gui.services.focus_manager import (
    FocusManager, collect_focusable_widgets, is_text_editing_widget,
)
from monitoring.poll_monitor import PollMonitor
from monitoring.watchdog_monitor import WatchdogMonitor
from monitoring.lifecycle import wait_for_monitor_quiescence
from utils.version import get_app_version

logger = logging.getLogger("SmartSorterPro")


def _history_terminal_status(cancelled: bool, errors: int, completed_count: int) -> str:
    if cancelled:
        return "cancelled"
    if errors:
        return "partially_completed" if completed_count else "failed"
    return "completed"


def _append_history_safely(**record_fields) -> None:
    """Archive metadata best-effort; archive failure must never change the operation result."""
    try:
        append_operation_record(create_history_record(**record_fields))
    except Exception:
        logger.exception(
            "Could not create operation history record; operation result is unchanged."
        )


def build_sort_confirmation_message(path: str, analysis_result: dict | None = None) -> str:
    """Build an explicit, data-backed confirmation for a manual sort."""
    lines = [
        "Будут обработаны только обычные файлы верхнего уровня выбранной папки.",
        f"Рабочая папка: {path}",
        "",
        "Файлы будут перемещены по правилам конфигурации. Дубликаты попадут "
        "в карантин, а не будут удалены.",
    ]
    if analysis_result is None:
        lines.extend([
            "",
            "Анализ для этой папки не найден. Рекомендуется сначала выполнить "
            "предварительный анализ.",
        ])
    else:
        lines.extend([
            "",
            "Последний предварительный анализ этой папки:",
            f"К перемещению: {analysis_result.get('planned', analysis_result.get('moved', 0))}",
            f"Дубликаты: {analysis_result.get('duplicates', 0)}",
            f"Пропущено: {analysis_result.get('skipped', 0)}",
            f"Ошибки: {analysis_result.get('errors', 0)}",
            "",
            "Это результат последнего предварительного плана. Если содержимое папки изменилось, "
            "фактические значения могут отличаться.",
        ])
    lines.extend(["", "Начать сортировку?"])
    return "\n".join(lines)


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

        self.sorting_in_progress = False
        self.sorting_lock = threading.Lock()
        self.cancel_event = threading.Event()
        self._ui_pump_after_id = None
        self._ui_event_dispatcher = UIEventDispatcher()

        self.operation_state = "Idle"
        self.controls_state = "normal"
        self.current_theme = "Dark"
        self.last_result = None
        self.last_stats = None
        self._last_analysis = None
        self._last_sort_plan = None
        self._active_operation_path = None
        self._active_operation_id = None
        self.last_status_text = "Папка не выбрана. Выберите рабочий каталог, чтобы начать."
        monitoring_config = get_config().get("monitoring", {})
        self._requested_monitor_mode = (
            "Watchdog" if monitoring_config.get("use_watchdog", False) else "Polling"
        )
        self._active_monitor_mode = None
        self._monitor_state = "Stopped"
        self._monitor_error = ""
        self._monitor_transition_id = 0
        self._monitor_transition_target = None
        self._monitor_transition_thread = None
        self._monitor_path = ""
        self._monitor_mode = ""
        self._use_watchdog = False

        self.poll_monitor = PollMonitor(self._auto_sort_callback)
        self.poll_monitor.set_scheduler(self.after)
        self.watchdog_monitor = WatchdogMonitor(self._auto_sort_callback)

        self.shell = ApplicationShell(
            self, self.navigate, get_app_version(), on_cancel=self.cancel_sorting
        )
        self.shell.grid(row=0, column=0, sticky="nsew")
        self.progress_bar = self.shell.progress_bar
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        host = self.shell.view_host
        self.views = {
            "dashboard": DashboardView(host, self),
            "analysis": AnalysisView(host, self),
            "sorting": SortingView(host, self),
            "protection": ProtectionView(host, self),
            "history": HistoryView(host, self),
            "recovery": RecoveryView(host, self),
            "monitoring": MonitoringView(host, self),
            "settings": SettingsView(host, self),
        }
        for view in self.views.values():
            view.grid(row=0, column=0, sticky="nsew")
            view.grid_remove()

        self.navigate("dashboard")
        self.focus_manager = FocusManager(
            self,
            self._keyboard_focusables,
            on_focus_out=self._on_keyboard_focus_out,
        )
        self.focus_manager.refresh()
        self.bind_all("<Control-s>", self._handle_ctrl_s, add="+")
        self.bind_all("<Control-f>", self._handle_ctrl_f, add="+")
        self.bind_all("<Control-z>", self._handle_ctrl_z, add="+")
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
    def last_analysis_for_selected_path(self) -> dict | None:
        """Return the last complete or partial plan summary for the selected folder."""
        analysis = self._last_analysis
        if not analysis or not self.selected_path:
            return None
        selected = os.path.normcase(os.path.abspath(self.selected_path))
        analyzed = os.path.normcase(os.path.abspath(analysis["path"]))
        return analysis["result"] if selected == analyzed else None

    @property
    def last_sort_plan_for_selected_path(self):
        """Return the immutable plan only when it belongs to the selected folder."""
        plan = self._last_sort_plan
        if plan is None or not self.selected_path:
            return None
        selected = os.path.normcase(os.path.abspath(self.selected_path))
        planned = os.path.normcase(os.path.abspath(plan.root_path))
        return plan if selected == planned else None

    @property
    def monitor_state(self) -> str:
        return self._monitor_state

    @property
    def requested_monitor_mode(self) -> str:
        return self._requested_monitor_mode

    @property
    def monitor_active_mode(self) -> str | None:
        return self._active_monitor_mode

    @property
    def is_monitoring(self) -> bool:
        return (
            self._monitor_state in {"Starting", "Running", "Stopping"}
            or (
                self._monitor_state == "Failed"
                and self._active_monitor_mode is not None
            )
            or self.poll_monitor.is_monitoring
            or self.watchdog_monitor.is_monitoring
        )

    @property
    def monitor_mode_text(self) -> str:
        return self._active_monitor_mode or self._requested_monitor_mode

    @property
    def monitor_status_text(self) -> str:
        labels = {
            "Stopped": "Остановлен",
            "Starting": "Запуск…",
            "Running": f"Активен · {self._active_monitor_mode or self._requested_monitor_mode}",
            "Stopping": "Остановка…",
            "Failed": "Ошибка мониторинга",
        }
        return labels.get(self._monitor_state, self._monitor_state)

    @property
    def monitor_detail_text(self) -> str:
        state = self._monitor_state
        if state == "Running":
            return (
                f"Активный режим: {self._active_monitor_mode}. "
                f"Наблюдаемая папка: {self._monitor_path or self.selected_path_display}"
            )
        if state == "Starting":
            return f"Запуск режима {self._requested_monitor_mode}…"
        if state == "Stopping":
            return "Ожидание завершения активного callback перед переключением режима."
        if state == "Failed":
            residual = (
                f" Предыдущий режим {self._active_monitor_mode} ещё не подтверждён как остановленный."
                if self._active_monitor_mode else ""
            )
            return f"{self._monitor_error or 'Не удалось изменить состояние мониторинга.'}{residual}"
        if not self.is_selected_path_valid:
            return "Выберите существующую обычную папку для запуска мониторинга."
        if (
            self._requested_monitor_mode == "Watchdog"
            and not self.watchdog_monitor.is_available
        ):
            return (
                "Выбран Watchdog, но зависимость недоступна. Установите watchdog "
                "или переключитесь на Polling. Автоматического fallback нет."
            )
        return f"Готов к запуску · выбранный режим: {self._requested_monitor_mode}"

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
        focus_manager = getattr(self, "focus_manager", None)
        if focus_manager is not None:
            focus_manager.refresh()

    def _keyboard_focusables(self):
        widgets = list(self.shell.navigation.buttons.values())
        widgets.append(self.shell.cancel_button)
        active_view = self.views.get(getattr(self, "active_view", None))
        if active_view is not None:
            widgets.extend(collect_focusable_widgets(active_view))
        return widgets

    def _on_keyboard_focus_out(self, widget):
        navigation_buttons = self.shell.navigation.buttons.values()
        if widget in navigation_buttons:
            self.shell.navigation.set_active(self.active_view)

    def _handle_ctrl_s(self, _event=None):
        if self.active_view != "settings":
            return None
        view = self.views.get("settings")
        if view is not None and getattr(view, "_dirty", False):
            view._save_category()
        return "break"

    def _handle_ctrl_f(self, _event=None):
        if self.active_view != "analysis":
            return None
        view = self.views.get("analysis")
        focus_search = getattr(view, "focus_search", None)
        if callable(focus_search):
            focus_search()
            return "break"
        return None

    def _handle_ctrl_z(self, _event=None):
        if self.active_view != "recovery":
            return None
        try:
            focused = self.focus_get()
        except Exception:
            focused = None
        if is_text_editing_widget(focused):
            return None
        self.start_undo_thread()
        return "break"

    def _refresh_header_status(self):
        if self.sorting_in_progress:
            self.shell.header.set_status("ОПЕРАЦИЯ", COLORS["warning"])
        elif self._monitor_state == "Failed":
            self.shell.header.set_status("ОШИБКА", COLORS["error"])
        elif self._monitor_state in {"Starting", "Stopping"}:
            self.shell.header.set_status("МОНИТОРИНГ", COLORS["warning"])
        elif self._monitor_state == "Running":
            self.shell.header.set_status("МОНИТОРИНГ", COLORS["success"])
        else:
            self.shell.header.set_status("ГОТОВО", COLORS["success"])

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
            self._active_operation_path = None
            self._active_operation_id = None
            self.operation_state = "Failed"
            self.last_status_text = f"Не удалось запустить операцию: {exc}"
            if not self._closing:
                self.progress_bar.stop()
                self.progress_bar.set(0.0)
                if getattr(self, "shell", None):
                    self.shell.set_operation_state(
                        None, "Failed", self.last_status_text, cancellable=False, progress=0.0
                    )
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
        if path is None:
            return

        journal_path = os.path.join(path, "sort_log.json")
        if os.path.lexists(journal_path):
            message = (
                "В выбранной папке уже существует sort_log.json. "
                "SmartSorterPro не перезапишет журнал, поскольку он может быть "
                "нужен для восстановления файлов. Сначала проверьте текущий журнал "
                "и завершите восстановление. Новая сортировка не запущена."
            )
            logger.warning(message)
            messagebox.showwarning("Требуется проверить журнал", message, parent=self)
            return

        analysis_result = self.last_analysis_for_selected_path
        confirmation = build_sort_confirmation_message(path, analysis_result)
        if not messagebox.askyesno(
            "Подтверждение сортировки",
            confirmation,
            icon="warning",
            default=messagebox.NO,
            parent=self,
        ):
            logger.info("Пользователь отменил запуск сортировки.")
            return

        if not self._try_acquire_sort_lock():
            return
        operation_id = uuid.uuid4().hex
        self._active_operation_id = operation_id
        self._last_analysis = None
        self._last_sort_plan = None
        self._active_operation_path = None
        self.cancel_event.clear()
        self.operation_state = "Sorting"
        self.last_status_text = "Сортировка выполняется. Файлы перемещаются по правилам конфигурации."
        self.set_gui_state("disabled")
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        self.shell.set_operation_state(
            operation_id, "Sorting", self.last_status_text,
            cancellable=True, progress=0.0,
        )
        save_last_directory(path)
        self._start_worker(self._run_sorting, (path, False, operation_id))

    def start_analysis_thread(self):
        path = self._validate_operation_path()
        if path is None or not self._try_acquire_sort_lock():
            return
        operation_id = uuid.uuid4().hex
        self._active_operation_id = operation_id
        self._last_analysis = None
        self._last_sort_plan = None
        self._active_operation_path = path
        self.cancel_event.clear()
        self.operation_state = "Scanning"
        self.last_status_text = "Предварительный анализ выполняется. Файлы не перемещаются."
        self.set_gui_state("disabled")
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        self.shell.set_operation_state(
            operation_id, "Scanning", self.last_status_text,
            cancellable=True, progress=0.0,
        )
        save_last_directory(path)
        self._start_worker(self._run_analysis, (path, operation_id))

    def cancel_sorting(self):
        if (
            not self.sorting_in_progress
            or self.operation_state not in {"Sorting", "Scanning"}
        ):
            return
        self.cancel_event.set()
        self.operation_state = "Cancelling"
        self.last_status_text = (
            "Запрос отмены отправлен. Операция завершится после безопасной точки остановки."
        )
        operation_id = self._active_operation_id
        self.shell.set_operation_state(
            operation_id, "Cancelling", self.last_status_text, cancellable=False
        )
        logger.info("Отмена операции запрошена пользователем.")
        self.refresh_views()

    def _run_analysis(self, path: str, operation_id: str):
        started = time.perf_counter()
        history_id = operation_id or uuid.uuid4().hex
        try:
            def update_progress(value):
                self._queue_progress_update(
                    operation_id,
                    value,
                    "Построение предварительного плана сортировки…",
                    state="Scanning",
                    cancellable=not self.cancel_event.is_set(),
                )

            plan = build_sort_plan(
                path,
                cancel_flag=self.cancel_event,
                progress_callback=update_progress,
            )
        except Exception as exc:
            logger.exception("Критическая ошибка при построении плана сортировки")
            row = PreviewItem(
                source_path=path,
                source_name=os.path.basename(path) or path,
                category=None,
                destination_path=None,
                reason="Analysis failed",
                outcome="error",
                error=str(exc),
            )
            plan = SortPlan(
                root_path=os.path.abspath(path),
                rows=(row,),
                summary=PlanSummary.from_rows((row,)),
                status="failed",
                errors=(str(exc),),
            )

        summary = plan.summary
        status = {
            "complete": "completed",
            "partial": "partially_completed",
            "cancelled": "cancelled",
            "failed": "failed",
        }.get(plan.status, "failed")
        _append_history_safely(
            operation_id=history_id,
            operation_type="analysis",
            trigger="manual",
            selected_folder=os.path.abspath(path),
            status=status,
            planned=summary.planned,
            duplicates=summary.quarantined,
            skipped=summary.skipped,
            errors=summary.errors,
            duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
        )
        self._ui_event_dispatcher.publish(
            UIEvent(UI_EVENT_ANALYSIS_DONE, (plan, operation_id))
        )

    def _run_sorting(self, path: str, dry_run: bool, operation_id: str | None = None):
        start_time = time.perf_counter()
        history_id = operation_id or uuid.uuid4().hex
        try:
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

            state = "Scanning" if dry_run else "Sorting"

            def update_progress(value):
                if dry_run:
                    message = "Выполняется предварительный анализ…"
                elif value < 0.7:
                    message = "Планирование перемещений…"
                else:
                    message = "Перемещение файлов…"
                self._queue_progress_update(
                    operation_id, value, message,
                    state=state,
                    cancellable=not self.cancel_event.is_set(),
                )

            moved, errors, skipped, duplicates = sort_directory(
                path, silent=False, dry_run=dry_run,
                progress_callback=update_progress, cancel_flag=self.cancel_event,
            )
            elapsed = max(time.perf_counter() - start_time, 0.001)
            _append_history_safely(
                operation_id=history_id,
                operation_type="analysis" if dry_run else "sort",
                trigger="manual",
                selected_folder=os.path.abspath(path),
                status=_history_terminal_status(
                    self.cancel_event.is_set(), errors, moved
                ),
                planned=max(0, moved - duplicates) if dry_run else None,
                moved=None if dry_run else moved,
                duplicates=duplicates,
                skipped=skipped,
                errors=errors,
                duration_ms=max(0, int(elapsed * 1000)),
            )
            speed = files_found / elapsed
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_STATS, (files_found, duplicates, errors, speed))
            )
            self._ui_event_dispatcher.publish(
                UIEvent(
                    UI_EVENT_SORTING_DONE,
                    (moved, errors, skipped, duplicates, dry_run, operation_id),
                )
            )
        except Exception:
            logger.exception("Критическая ошибка при обработке папки")
            _append_history_safely(
                operation_id=history_id,
                operation_type="analysis" if dry_run else "sort",
                trigger="manual",
                selected_folder=os.path.abspath(path),
                status="failed",
                errors=1,
                duration_ms=max(0, int((time.perf_counter() - start_time) * 1000)),
            )
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_SORTING_DONE, (0, 1, 0, 0, dry_run, operation_id))
            )

    def _sorting_done(
        self, moved: int, errors: int, skipped: int, duplicates: int,
        dry_run: bool, operation_id: str | None = None,
    ):
        active_id = getattr(self, "_active_operation_id", None)
        if operation_id is not None and operation_id != active_id:
            return
        self._release_sort_lock()
        if self._closing:
            self._active_operation_path = None
            self._active_operation_id = None
            self._finish_close_when_idle()
            return

        cancelled = self.cancel_event.is_set()
        completed_path = self._active_operation_path
        self._active_operation_path = None
        self._active_operation_id = None
        self.last_result = {
            "moved": moved, "errors": errors, "skipped": skipped,
            "duplicates": duplicates, "dry_run": dry_run, "cancelled": cancelled,
        }
        if dry_run and not cancelled and completed_path and not errors:
            self._last_analysis = {
                "path": completed_path,
                "result": dict(self.last_result),
            }
        else:
            self._last_analysis = None
            if not dry_run:
                self._last_sort_plan = None
        self.progress_bar.stop()
        if not cancelled:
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
        shell = getattr(self, "shell", None)
        if shell is not None:
            shell.set_operation_state(
                None, self.operation_state, self.last_status_text,
                cancellable=False, progress=1.0 if not cancelled else None,
            )
        logger.info(self.last_status_text)
        self.set_gui_state("normal")

    def _analysis_done(self, plan: SortPlan, operation_id: str | None = None):
        active_id = getattr(self, "_active_operation_id", None)
        if operation_id is not None and operation_id != active_id:
            return
        self._release_sort_lock()
        if self._closing:
            self._active_operation_path = None
            self._active_operation_id = None
            self._finish_close_when_idle()
            return

        cancelled = plan.status == "cancelled" or self.cancel_event.is_set()
        self._active_operation_path = None
        self._active_operation_id = None
        self._last_sort_plan = plan
        summary = plan.summary
        result = {
            "moved": summary.moved,
            "planned": summary.planned,
            "errors": summary.errors,
            "skipped": summary.skipped,
            "duplicates": summary.quarantined,
            "dry_run": True,
            "cancelled": cancelled,
        }
        self.last_result = dict(result)
        if not cancelled and plan.status in {"complete", "partial"}:
            self._last_analysis = {"path": plan.root_path, "result": dict(result)}
        else:
            self._last_analysis = None

        self.progress_bar.stop()
        if plan.status in {"complete", "partial"} and not cancelled:
            self.progress_bar.set(1.0)

        if cancelled:
            self.operation_state = "Cancelled"
            self.last_status_text = (
                f"Анализ отменён. Неполный план не будет использован для сортировки. "
                f"Успело сформироваться строк: {len(plan.rows)}."
            )
        elif plan.status == "failed":
            self.operation_state = "Failed"
            self.last_status_text = (
                plan.errors[0] if plan.errors else "Не удалось выполнить анализ выбранной папки."
            )
        elif plan.status == "partial":
            self.operation_state = "PartiallyCompleted"
            self.last_status_text = (
                f"Анализ завершён частично: к перемещению {summary.planned}, "
                f"дубликатов {summary.quarantined}, ошибок {summary.errors}, "
                f"пропущено {summary.skipped}."
            )
        else:
            self.operation_state = "PreviewReady"
            self.last_status_text = (
                f"Анализ завершён: к перемещению {summary.planned}, "
                f"дубликатов {summary.quarantined}, пропущено {summary.skipped}, "
                f"ошибок {summary.errors}."
            )
        shell = getattr(self, "shell", None)
        if shell is not None:
            shell.set_operation_state(
                None,
                self.operation_state,
                self.last_status_text,
                cancellable=False,
                progress=1.0 if not cancelled and plan.status in {"complete", "partial"} else None,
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
        operation_id = uuid.uuid4().hex
        self._active_operation_id = operation_id
        self.operation_state = "UndoRunning"
        self.last_status_text = "Восстановление файлов выполняется."
        self.set_gui_state("disabled")
        self.progress_bar.stop()
        self.shell.set_operation_state(
            operation_id, "UndoRunning", self.last_status_text, cancellable=False
        )
        self._start_worker(self._run_undo, (path, operation_id))

    def _run_undo(self, path: str, operation_id: str | None = None):
        started = time.perf_counter()
        history_id = operation_id or uuid.uuid4().hex
        try:
            restored, errors = undo_sorting(path)
            _append_history_safely(
                operation_id=history_id,
                operation_type="undo",
                trigger="manual",
                selected_folder=os.path.abspath(path),
                status=_history_terminal_status(False, errors, restored),
                restored=restored,
                errors=errors,
                duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
            )
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_UNDO_DONE, (restored, errors, operation_id))
            )
        except Exception:
            logger.exception("Критическая ошибка при восстановлении файлов")
            _append_history_safely(
                operation_id=history_id,
                operation_type="undo",
                trigger="manual",
                selected_folder=os.path.abspath(path),
                status="failed",
                errors=1,
                duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
            )
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_UNDO_DONE, (0, 1, operation_id))
            )

    def _undo_done(
        self, restored: int, errors: int, operation_id: str | None = None
    ):
        active_id = getattr(self, "_active_operation_id", None)
        if operation_id is not None and operation_id != active_id:
            return
        self._release_sort_lock()
        self._active_operation_id = None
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
        shell = getattr(self, "shell", None)
        if shell is not None:
            shell.set_operation_state(
                None, self.operation_state, self.last_status_text,
                cancellable=False, progress=0.0,
            )
        logger.info(self.last_status_text)
        self.set_gui_state("normal")

    def set_monitor_mode(self, mode: str) -> bool:
        """Persist the requested mode and serialize a live mode transition."""
        if mode not in {"Polling", "Watchdog"}:
            logger.warning("Игнорируется неизвестный режим мониторинга: %s", mode)
            self.refresh_views()
            return False
        if self._monitor_state in {"Starting", "Stopping"}:
            return False
        if self.sorting_in_progress:
            messagebox.showwarning(
                "Операция занята",
                "Изменить режим мониторинга можно после завершения текущей операции.",
                parent=self,
            )
            self.refresh_views()
            return False

        if (
            mode == self._requested_monitor_mode
            and not (
                self._monitor_state == "Failed"
                and self._active_monitor_mode is not None
            )
            and self._active_monitor_mode in {None, mode}
        ):
            self.refresh_views()
            return True

        candidate = copy.deepcopy(self.get_config())
        candidate.setdefault("monitoring", {})["use_watchdog"] = mode == "Watchdog"
        if not save_config(candidate):
            messagebox.showerror(
                "Ошибка конфигурации",
                "Не удалось сохранить выбранный режим мониторинга.",
                parent=self,
            )
            self.refresh_views()
            return False
        reload_config()
        self._requested_monitor_mode = mode
        logger.info("Выбран режим мониторинга: %s", mode)

        if self._active_monitor_mode is not None:
            self._begin_monitor_transition(mode)
        else:
            self.refresh_views()
        return True

    def toggle_monitoring(self):
        """Start, stop or retry a serialized monitoring transition."""
        if self._monitor_state in {"Starting", "Stopping"}:
            return
        if self._monitor_state == "Running" or self._active_monitor_mode is not None:
            self._begin_monitor_transition(None)
            return
        if self.sorting_in_progress:
            messagebox.showwarning(
                "Операция занята",
                "Дождитесь завершения текущей операции.",
                parent=self,
            )
            return
        self._start_monitor(self._requested_monitor_mode)

    def _start_monitor(self, mode: str) -> bool:
        if self._closing:
            return False
        self._monitor_state = "Starting"
        self._monitor_error = ""
        self.refresh_views()
        if self.sorting_in_progress:
            self._monitor_state = "Failed"
            self._monitor_error = "Дождитесь завершения текущей файловой операции."
            self.refresh_views()
            return False

        path = self._validate_operation_path()
        if path is None:
            self._monitor_state = "Failed"
            self._monitor_error = "Не выбрана допустимая рабочая папка."
            self.refresh_views()
            return False

        try:
            if mode == "Watchdog":
                if not self.watchdog_monitor.is_available:
                    raise RuntimeError(
                        "Watchdog недоступен. Установите зависимость или выберите Polling."
                    )
                self.watchdog_monitor.start(path)
                if not self.watchdog_monitor.is_monitoring:
                    raise RuntimeError("Watchdog не подтвердил запуск.")
            elif mode == "Polling":
                interval = self.get_config().get("monitoring", {}).get(
                    "poll_interval_ms", 5000
                )
                self.poll_monitor.start(path, interval)
                if not self.poll_monitor.is_monitoring:
                    raise RuntimeError("Polling не подтвердил запуск.")
            else:
                raise ValueError(f"Неизвестный режим мониторинга: {mode}")

            self._active_monitor_mode = mode
            self._monitor_path = path
            self._monitor_mode = mode
            self._use_watchdog = mode == "Watchdog"
            self._monitor_state = "Running"
            logger.info("Мониторинг запущен: %s (%s)", path, mode)
            self.refresh_views()
            return True
        except Exception as exc:
            logger.exception("Не удалось запустить режим мониторинга %s", mode)
            self._monitor_state = "Failed"
            self._monitor_error = str(exc)
            if not self.poll_monitor.is_quiescent:
                self._active_monitor_mode = "Polling"
                self.poll_monitor.stop()
            elif not self.watchdog_monitor.is_quiescent:
                self._active_monitor_mode = "Watchdog"
            else:
                self._active_monitor_mode = None
                self._monitor_path = ""
                self._monitor_mode = ""
                self._use_watchdog = False
            self.refresh_views()
            messagebox.showerror("Ошибка мониторинга", self._monitor_error, parent=self)
            if self._active_monitor_mode is not None:
                self._begin_monitor_transition(None)
            return False

    def _begin_monitor_transition(self, target_mode: str | None) -> bool:
        if target_mode not in {None, "Polling", "Watchdog"}:
            raise ValueError(f"Unknown monitoring target: {target_mode}")
        if self._monitor_state in {"Starting", "Stopping"}:
            return False

        current_mode = self._active_monitor_mode
        if current_mode is None:
            if target_mode is None:
                self._monitor_state = "Stopped"
                self._monitor_path = ""
                self.refresh_views()
                return True
            return self._start_monitor(target_mode)

        if current_mode == "Polling":
            # PollMonitor owns a Tk after() callback; cancel it on the Tk thread.
            self.poll_monitor.stop()

        self._monitor_transition_id += 1
        transition_id = self._monitor_transition_id
        self._monitor_transition_target = target_mode
        self._monitor_state = "Stopping"
        self._monitor_error = ""
        self.refresh_views()
        worker = threading.Thread(
            target=self._stop_monitor_worker,
            args=(transition_id, current_mode, target_mode),
            daemon=False,
        )
        self._monitor_transition_thread = worker
        try:
            worker.start()
            return True
        except Exception as exc:
            logger.exception("Не удалось запустить поток остановки мониторинга")
            self._monitor_state = "Failed"
            self._monitor_error = f"Не удалось остановить мониторинг: {exc}"
            self.refresh_views()
            return False

    def _stop_monitor_worker(
        self,
        transition_id: int,
        current_mode: str,
        target_mode: str | None,
    ) -> None:
        """Stop the selected monitor and wait until no callback can still run."""
        error = None
        try:
            monitor = (
                self.poll_monitor if current_mode == "Polling"
                else self.watchdog_monitor
            )
            if current_mode == "Watchdog":
                stopped = monitor.stop()
                if stopped is False:
                    raise TimeoutError(
                        "Поток Watchdog не завершился; новый монитор не будет запущен."
                    )

            if not wait_for_monitor_quiescence(monitor, timeout=30):
                raise TimeoutError(
                    f"Режим {current_mode} не завершил callback за 30 секунд."
                )
            if monitor.is_monitoring or not monitor.is_quiescent:
                raise RuntimeError(
                    f"Режим {current_mode} не подтвердил полную остановку."
                )
        except Exception as exc:
            error = str(exc)
            logger.exception("Не удалось безопасно завершить режим %s", current_mode)

        self._ui_event_dispatcher.publish(
            UIEvent(
                UI_EVENT_MONITOR_TRANSITION_DONE,
                (transition_id, current_mode, target_mode, error),
            )
        )

    def _monitor_transition_done(
        self,
        transition_id: int,
        previous_mode: str,
        target_mode: str | None,
        error: str | None,
    ) -> None:
        if transition_id != self._monitor_transition_id or self._closing:
            return
        self._monitor_transition_thread = None
        self._monitor_transition_target = None
        if error:
            self._monitor_state = "Failed"
            self._monitor_error = error
            monitor = (
                self.poll_monitor if previous_mode == "Polling"
                else self.watchdog_monitor
            )
            if monitor.is_quiescent:
                self._active_monitor_mode = None
                self._monitor_path = ""
                self._monitor_mode = ""
                self._use_watchdog = False
            self.refresh_views()
            return

        self._active_monitor_mode = None
        self._monitor_path = ""
        self._monitor_mode = ""
        self._use_watchdog = False
        self._monitor_state = "Stopped"
        if target_mode is None:
            self.refresh_views()
            logger.info("Мониторинг остановлен.")
            return
        self._start_monitor(target_mode)

    def _auto_sort_callback(self, path: str):
        """Callback для мониторинга; core lock сериализует файловые операции."""
        operation_id = uuid.uuid4().hex
        started = time.perf_counter()
        try:
            moved, errors, skipped, duplicates = sort_directory(
                path, silent=True, dry_run=False, cancel_flag=self.cancel_event
            )
            elapsed_ms = max(0, int((time.perf_counter() - started) * 1000))
            _append_history_safely(
                operation_id=operation_id,
                operation_type="sort",
                trigger="monitoring",
                selected_folder=os.path.abspath(path),
                status=_history_terminal_status(
                    self.cancel_event.is_set(), errors, moved
                ),
                moved=moved,
                duplicates=duplicates,
                skipped=skipped,
                errors=errors,
                duration_ms=elapsed_ms,
            )
        except Exception:
            logger.exception("Ошибка автоматической сортировки")
            _append_history_safely(
                operation_id=operation_id,
                operation_type="sort",
                trigger="monitoring",
                selected_folder=os.path.abspath(path),
                status="failed",
                errors=1,
                duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
            )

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
        self.log_handler = TextHandler(max_records=1000)
        self.log_handler.setLevel(logging.INFO)
        self.log_handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
        )
        logger.addHandler(self.log_handler)

    def _append_log_batch(self, messages: list[str]):
        if messages:
            self.views["sorting"].append_messages(messages)

    def _queue_progress_update(
        self,
        operation_id: str,
        value: float | None,
        message: str,
        *,
        state: str,
        cancellable: bool,
        completed: int | None = None,
        total: int | None = None,
    ) -> bool:
        if not operation_id:
            return False
        cancel_event = getattr(self, "cancel_event", None)
        if cancel_event is not None and cancel_event.is_set():
            state = "Cancelling"
            message = "Ожидание безопасной остановки…"
            cancellable = False
        try:
            progress = (
                None if value is None
                else max(0.0, min(1.0, float(value)))
            )
            snapshot = OperationProgress(
                operation_id=operation_id,
                state=state,
                progress=progress,
                completed=completed,
                total=total,
                message=message,
                cancellable=cancellable,
            )
        except (TypeError, ValueError):
            return False
        return self._ui_event_dispatcher.publish_coalesced(
            f"operation:{operation_id}",
            UIEvent(UI_EVENT_OPERATION_PROGRESS, (snapshot,)),
        )

    def _drain_ui_updates(self):
        """Updates widgets and dispatches worker events on the Tk main thread."""
        self._ui_pump_after_id = None
        if self._closing:
            return
        try:
            messages = self.log_handler.drain()
            if messages:
                self._append_log_batch(messages)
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
        completion_events = (
            UI_EVENT_SORTING_DONE, UI_EVENT_UNDO_DONE, UI_EVENT_ANALYSIS_DONE,
        )
        cancel_event = getattr(self, "cancel_event", None)
        cancel_requested = cancel_event is not None and cancel_event.is_set()
        for event in dispatcher.drain():
            if closing or self._closing:
                if event.name in completion_events:
                    self._release_sort_lock()
                    self._active_operation_id = None
                continue
            try:
                if event.name == UI_EVENT_STATS:
                    self.update_stats(*event.args)
                elif event.name == UI_EVENT_OPERATION_PROGRESS:
                    progress = event.args[0]
                    if (
                        progress.operation_id == self._active_operation_id
                        and not (cancel_requested and progress.cancellable)
                    ):
                        self.shell.set_operation_progress(progress)
                elif event.name == UI_EVENT_ANALYSIS_DONE:
                    self._analysis_done(*event.args)
                elif event.name == UI_EVENT_SORTING_DONE:
                    self._sorting_done(*event.args)
                elif event.name == UI_EVENT_UNDO_DONE:
                    self._undo_done(*event.args)
                elif event.name == UI_EVENT_MONITOR_TRANSITION_DONE:
                    self._monitor_transition_done(*event.args)
                else:
                    logger.warning("Неизвестное UI-событие: %s", event.name)
            except Exception:
                logger.exception("Ошибка обработки UI-события: %s", event.name)

    def _on_close(self):
        if self._closing:
            return
        self._closing = True
        if self._ui_pump_after_id is not None:
            try:
                self.after_cancel(self._ui_pump_after_id)
            except tk.TclError:
                pass
            self._ui_pump_after_id = None
        self.cancel_event.set()
        if self._monitor_state != "Stopping":
            try:
                if self._active_monitor_mode == "Polling" or self.poll_monitor.is_monitoring:
                    self.poll_monitor.stop()
                if (
                    self._active_monitor_mode == "Watchdog"
                    or not self.watchdog_monitor.is_quiescent
                ):
                    self.watchdog_monitor.stop()
            except Exception:
                logger.exception("Ошибка остановки мониторинга при закрытии")
        handler = getattr(self, "log_handler", None)
        if handler:
            logger.removeHandler(handler)
            handler.close()
        self._finish_close_when_idle()

    def _finish_close_when_idle(self):
        dispatcher = getattr(self, "_ui_event_dispatcher", None)
        if dispatcher is not None:
            self._dispatch_ui_events(closing=True)
        transition_thread = getattr(self, "_monitor_transition_thread", None)
        poll_idle = getattr(
            self.poll_monitor, "is_quiescent", not self.poll_monitor._lock.locked()
        )
        watchdog_idle = getattr(
            self.watchdog_monitor, "is_quiescent",
            not self.watchdog_monitor._lock.locked(),
        )
        if (
            self.sorting_lock.locked()
            or not poll_idle
            or not watchdog_idle
            or (transition_thread is not None and transition_thread.is_alive())
        ):
            self.after(100, self._finish_close_when_idle)
            return
        if dispatcher is not None:
            dispatcher.close()
        self.destroy()
