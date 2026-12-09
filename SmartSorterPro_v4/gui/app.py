"""
Главное окно приложения SmartSorterPro v4.

Интегрирует все модули: сортировку, откат, мониторинг, конфигурацию.
Объединяет лучшее из v4.3.3 (монолит) и v3 (модульная архитектура).
"""

import logging
from collections import deque
import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from core.sorter import sort_directory
from core.undo import undo_sorting
from core.path_utils import is_reparse_point
from utils.version import get_app_version
from core.config_loader import get_config, reload_config, get_last_directory, save_last_directory
from monitoring.poll_monitor import PollMonitor
from monitoring.watchdog_monitor import WatchdogMonitor
from gui.services.ui_event_dispatcher import (
    UIEvent,
    UIEventDispatcher,
    UI_EVENT_STATS,
    UI_EVENT_SORTING_DONE,
    UI_EVENT_UNDO_DONE,
)

logger = logging.getLogger("SmartSorterPro")

# Настройка темы по умолчанию
ctk.set_appearance_mode("System")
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
    """Главное окно приложения."""

    # Доступные темы оформления
    THEMES = ["System", "Dark", "Light"]

    def __init__(self):
        super().__init__()

        self.title(f"Smart Pro Sorter v{get_app_version()}")
        self.geometry("760x600")
        self.resizable(True, True)
        self.minsize(700, 500)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._closing = False

        # Состояния
        self.sorting_in_progress = False
        self.sorting_lock = threading.Lock()
        self.cancel_event = threading.Event()
        self._progress_lock = threading.Lock()
        self._pending_progress = None
        self._ui_pump_after_id = None
        self._ui_event_dispatcher = UIEventDispatcher()

        # Мониторинг
        self.poll_monitor = PollMonitor(self._auto_sort_callback)
        self.poll_monitor.set_scheduler(self.after)

        self.watchdog_monitor = WatchdogMonitor(self._auto_sort_callback)
        self._use_watchdog = False

        # Настройка сетки
        self.grid_rowconfigure(6, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # --- ЗАГОЛОВОК И ТЕМЫ ---
        self._build_header()

        # --- ПУТЬ ---
        self._build_path_section()

        # --- СТАТИСТИКА ---
        self._build_stats_section()

        # --- КНОПКИ ---
        self._build_controls()

        # --- ПРОГРЕСС-БАР ---
        self._build_progress()

        # --- ЖУРНАЛ ОПЕРАЦИЙ ---
        self._build_log_section()

        # --- Drag & Drop ---
        self._setup_drag_drop()

        # Подключение логгера
        self._setup_logging()

        # Восстанавливаем последний путь
        last_dir = get_last_directory()
        if last_dir:
            self.entry_path.insert(0, last_dir)
            logger.info("Восстановлен последний путь: %s", last_dir)

        logger.info("Smart Pro Sorter v4 запущен")
        self._ui_pump_after_id = self.after(50, self._drain_ui_updates)

    def _build_header(self):
        """Строит заголовок и выбор темы."""
        self.frame_header = ctk.CTkFrame(self, fg_color="transparent")
        self.frame_header.grid(row=0, column=0, padx=20, pady=(15, 5), sticky="ew")
        self.frame_header.grid_columnconfigure(0, weight=1)

        self.label_title = ctk.CTkLabel(
            self.frame_header,
            text=f"Smart Pro Sorter v{get_app_version()}",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
        )
        self.label_title.grid(row=0, column=0, sticky="w")

        self.theme_label = ctk.CTkLabel(self.frame_header, text="Тема:")
        self.theme_label.grid(row=0, column=1, padx=(10, 5), sticky="e")

        self.theme_option = ctk.CTkOptionMenu(
            self.frame_header,
            values=self.THEMES,
            command=self.change_theme,
            width=110,
        )
        self.theme_option.grid(row=0, column=2, sticky="e")
        self.theme_option.set("System")

    def _build_path_section(self):
        """Строит секцию выбора пути."""
        self.frame_path = ctk.CTkFrame(self)
        self.frame_path.grid(row=1, column=0, padx=20, pady=5, sticky="ew")
        self.frame_path.grid_columnconfigure(0, weight=1)

        self.label_path = ctk.CTkLabel(
            self.frame_path,
            text="Путь к папке для сортировки:",
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        self.label_path.grid(row=0, column=0, padx=15, pady=(8, 2), sticky="w")

        self.entry_path = ctk.CTkEntry(
            self.frame_path,
            placeholder_text="Выберите папку или перетащите её в окно...",
        )
        self.entry_path.grid(row=1, column=0, padx=15, pady=(0, 10), sticky="ew")

        self.btn_browse = ctk.CTkButton(
            self.frame_path,
            text="Обзор...",
            width=100,
            command=self.select_folder,
        )
        self.btn_browse.grid(row=1, column=1, padx=(0, 15), pady=(0, 10), sticky="e")

    def _build_stats_section(self):
        """Строит блок статистики."""
        self.frame_stats = ctk.CTkFrame(self)
        self.frame_stats.grid(row=2, column=0, padx=20, pady=5, sticky="ew")
        self.frame_stats.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.stats_labels = {}
        stats_data = [
            ("files", "📁 Файлов в папке: 0"),
            ("duplicates", "📦 Дубликатов: 0"),
            ("errors", "⚠ Ошибок: 0"),
            ("speed", "⚡ Скорость: 0 файлов/сек"),
        ]
        for i, (key, text) in enumerate(stats_data):
            frame = ctk.CTkFrame(self.frame_stats, fg_color="transparent")
            frame.grid(row=0, column=i, padx=5, pady=5, sticky="ew")
            label = ctk.CTkLabel(
                frame,
                text=text,
                font=ctk.CTkFont(family="Segoe UI", size=12),
            )
            label.pack(expand=True)
            self.stats_labels[key] = label

    def _build_controls(self):
        """Строит управляющие кнопки."""
        self.frame_controls = ctk.CTkFrame(self, fg_color="transparent")
        self.frame_controls.grid(row=3, column=0, padx=20, pady=8, sticky="ew")
        self.frame_controls.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.btn_analyze = ctk.CTkButton(
            self.frame_controls,
            text="🔍 Анализ",
            fg_color="#e67e22",
            hover_color="#d35400",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.start_analysis_thread,
            height=38,
        )
        self.btn_analyze.grid(row=0, column=0, padx=(0, 3), sticky="ew")

        self.btn_start = ctk.CTkButton(
            self.frame_controls,
            text="▶ Навести порядок",
            fg_color="#2ecc71",
            hover_color="#27ae60",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.start_sorting_thread,
            height=38,
        )
        self.btn_start.grid(row=0, column=1, padx=3, sticky="ew")

        self.btn_cancel = ctk.CTkButton(
            self.frame_controls,
            text="⏹ Отмена",
            fg_color="#e74c3c",
            hover_color="#c0392b",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.cancel_sorting,
            height=38,
            state="disabled",
        )
        self.btn_cancel.grid(row=0, column=2, padx=3, sticky="ew")

        self.btn_undo = ctk.CTkButton(
            self.frame_controls,
            text="↩ Откат",
            fg_color="#7f8c8d",
            hover_color="#95a5a6",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.start_undo_thread,
            height=38,
        )
        self.btn_undo.grid(row=0, column=3, padx=3, sticky="ew")

        self.btn_monitor = ctk.CTkButton(
            self.frame_controls,
            text="👁 Слежение",
            fg_color="#3498db",
            hover_color="#2980b9",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.toggle_monitoring,
            height=38,
        )
        self.btn_monitor.grid(row=0, column=4, padx=(3, 0), sticky="ew")

    def _build_progress(self):
        """Строит прогресс-бар."""
        self.progress_bar = ctk.CTkProgressBar(self, height=8)
        self.progress_bar.grid(row=4, column=0, padx=20, pady=8, sticky="ew")
        self.progress_bar.set(0.0)

    def _build_log_section(self):
        """Строит секцию журнала операций."""
        self.label_console = ctk.CTkLabel(
            self,
            text="Журнал операций:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.label_console.grid(row=5, column=0, padx=20, pady=(5, 2), sticky="w")

        self.textbox_logs = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(family="Consolas", size=11),
            state="disabled",
            wrap="word",
        )
        self.textbox_logs.grid(row=6, column=0, padx=20, pady=(0, 15), sticky="nsew")

    def _on_close(self):
        """Останавливает мониторинг и ждёт завершения фоновой сортировки."""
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
        try:
            self.poll_monitor.stop()
        except Exception:
            logger.exception("Ошибка остановки polling при закрытии")
        try:
            self.watchdog_monitor.stop()
        except Exception:
            logger.exception("Ошибка остановки watchdog при закрытии")
        handler = getattr(self, "log_handler", None)
        if handler:
            logger.removeHandler(handler)
            handler.close()
        self._finish_close_when_idle()

    def _finish_close_when_idle(self):
        """Обрабатывает завершения worker-ов и ждёт освобождения monitor locks."""
        dispatcher = getattr(self, "_ui_event_dispatcher", None)
        if dispatcher is not None:
            # При закрытии UI больше не обновляется, но completion events всё
            # равно должны освободить operation lock до уничтожения окна.
            self._dispatch_ui_events(closing=True)

        if (
            self.sorting_lock.locked()
            or self.poll_monitor._lock.locked()
            or self.watchdog_monitor._lock.locked()
        ):
            self.after(100, self._finish_close_when_idle)
            return

        if dispatcher is not None:
            dispatcher.close()
        self.destroy()

    def _setup_drag_drop(self):
        """Подключает нативный tkdnd, если необязательная библиотека доступна."""
        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD

            # CustomTkinter создаёт собственный Tk root, поэтому загружаем
            # tkdnd в существующий Tcl interpreter, а не создаём второй root.
            TkinterDnD._require(self)
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
            logger.info("Drag & Drop включён")
        except (ImportError, RuntimeError, tk.TclError, AttributeError) as exc:
            logger.info("Drag & Drop недоступен; используйте кнопку «Обзор»: %s", exc)

    def _on_drop(self, event):
        """Принимает одну папку из системного списка путей Tcl."""
        try:
            dropped_paths = self.tk.splitlist(event.data)
            if len(dropped_paths) != 1 or not os.path.isdir(dropped_paths[0]):
                logger.warning("Перетащите в окно одну существующую папку")
                return
            folder_path = os.path.abspath(dropped_paths[0])
            self.entry_path.configure(state="normal")
            self.entry_path.delete(0, tk.END)
            self.entry_path.insert(0, folder_path)
            save_last_directory(folder_path)
            logger.info("Папка перетащена: %s", folder_path)
        except (tk.TclError, OSError, TypeError) as exc:
            logger.error("Ошибка Drag & Drop: %s", exc)

    def _setup_logging(self):
        """Подключает INFO-логи к ограниченному буферу, не вызывая Tk из worker."""
        logger.setLevel(logging.INFO)
        self.log_handler = TextHandler(max_records=1000)
        self.log_handler.setLevel(logging.INFO)
        self.log_handler.setFormatter(
            logging.Formatter(
                "%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"
            )
        )
        logger.addHandler(self.log_handler)

    def _append_log_batch(self, messages: list[str]):
        """Добавляет пакет строк одним обновлением Tk-текстового поля."""
        if not messages:
            return
        try:
            if not self.textbox_logs.winfo_exists():
                return
            self.textbox_logs.configure(state="normal")
            self.textbox_logs.insert("end", "\n".join(messages) + "\n")
            lines = int(self.textbox_logs.index("end-1c").split(".")[0])
            if lines > 1000:
                self.textbox_logs.delete("1.0", f"{lines - 1000}.0")
            self.textbox_logs.see("end")
            self.textbox_logs.configure(state="disabled")
        except tk.TclError:
            return

    def _queue_progress_update(self, value: float):
        """Сохраняет последнее значение прогресса; частые обновления объединяются."""
        try:
            progress = max(0.0, min(1.0, float(value)))
        except (TypeError, ValueError):
            return
        with self._progress_lock:
            self._pending_progress = progress

    def _drain_ui_updates(self):
        """Пакетно обновляет GUI из главного потока не чаще 20 раз в секунду."""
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
        """Dispatches immutable worker events on the Tk main thread only."""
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

    def change_theme(self, new_theme: str):
        """Изменяет тему оформления."""
        ctk.set_appearance_mode(new_theme)
        logger.info("Тема изменена: %s", new_theme)

    def select_folder(self):
        """Открывает диалог выбора папки."""
        folder_selected = filedialog.askdirectory()
        if folder_selected:
            self.entry_path.delete(0, tk.END)
            self.entry_path.insert(0, folder_selected)
            save_last_directory(folder_selected)
            logger.info("Выбрана рабочая директория: %s", folder_selected)

    def set_gui_state(self, state: str):
        """Включение/выключение элементов управления во время работы."""
        self.entry_path.configure(state=state)
        self.btn_browse.configure(state=state)
        self.btn_analyze.configure(state=state)
        self.btn_start.configure(state=state)
        self.btn_undo.configure(state=state)

        if state == "disabled":
            self.btn_monitor.configure(state="disabled")
            self.btn_cancel.configure(state="normal")
        else:
            self.btn_monitor.configure(state="normal")
            self.btn_cancel.configure(state="disabled")

    def update_stats(
        self, files: int = 0, duplicates: int = 0, errors: int = 0, speed: float = 0
    ):
        """Обновляет измеряемую статистику текущего прохода."""
        self.stats_labels["files"].configure(text=f"📁 Файлов в папке: {files}")
        self.stats_labels["duplicates"].configure(text=f"📦 Дубликатов: {duplicates}")
        self.stats_labels["errors"].configure(text=f"⚠ Ошибок: {errors}")
        self.stats_labels["speed"].configure(
            text=f"⚡ Скорость: {speed:.1f} файлов/сек"
        )

    def _try_acquire_sort_lock(self) -> bool:
        """Пытается захватить блокировку сортировки."""
        if not self.sorting_lock.acquire(blocking=False):
            logger.warning("Сортировка уже выполняется! Дождитесь завершения.")
            messagebox.showwarning(
                "Внимание", "Сортировка уже выполняется! Дождитесь завершения."
            )
            return False
        self.sorting_in_progress = True
        return True

    def _release_sort_lock(self):
        """Освобождает блокировку сортировки."""
        self.sorting_in_progress = False
        if self.sorting_lock.locked():
            self.sorting_lock.release()

    def _start_worker(self, target, args) -> bool:
        """Start a non-daemon worker and recover UI/lock state on failure."""
        worker = threading.Thread(target=target, args=args, daemon=False)
        try:
            worker.start()
            return True
        except Exception as exc:
            logger.exception("Не удалось запустить фоновую операцию")
            self._release_sort_lock()
            if not self._closing:
                self.progress_bar.stop()
                self.progress_bar.set(0.0)
                self.set_gui_state("normal")
                messagebox.showerror("Ошибка запуска", f"Не удалось запустить операцию: {exc}")
            else:
                self._finish_close_when_idle()
            return False

    def start_sorting_thread(self):
        """Запускает сортировку в фоновом потоке."""
        path = self.entry_path.get()
        if not path or not os.path.isdir(path) or is_reparse_point(path):
            messagebox.showwarning("Внимание", "Выберите обычную папку без symlink/reparse point.")
            return

        if not self._try_acquire_sort_lock():
            return

        self.cancel_event.clear()
        self.set_gui_state("disabled")
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)

        # Сохраняем путь
        save_last_directory(path)

        self._start_worker(self._run_sorting, (path, False))

    def start_analysis_thread(self):
        """Запускает анализ (dry-run) в фоновом потоке."""
        path = self.entry_path.get()
        if not path or not os.path.isdir(path) or is_reparse_point(path):
            messagebox.showwarning("Внимание", "Выберите обычную папку без symlink/reparse point.")
            return

        if not self._try_acquire_sort_lock():
            return

        self.cancel_event.clear()
        self.set_gui_state("disabled")
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)

        self._start_worker(self._run_sorting, (path, True))

    def cancel_sorting(self):
        """Отменяет текущую сортировку."""
        self.cancel_event.set()
        logger.info("Отмена сортировки запрошена пользователем...")

    def _run_sorting(self, path: str, dry_run: bool):
        """Запускает сортировку и обновляет UI по завершению."""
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

            def update_progress(val):
                self._queue_progress_update(val)

            moved, errors, skipped, duplicates = sort_directory(
                path,
                silent=False,
                dry_run=dry_run,
                progress_callback=update_progress,
                cancel_flag=self.cancel_event,
            )

            # Карантин перемещает файлы внутри выбранной папки, поэтому не
            # заявляем об освобождении места. Скорость измеряется по времени прохода.
            elapsed = max(time.perf_counter() - start_time, 0.001)
            speed = files_found / elapsed
            # Completion callback всегда выполняется, чтобы освободить sorting_lock.
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_STATS, (files_found, duplicates, errors, speed))
            )
            self._ui_event_dispatcher.publish(
                UIEvent(
                    UI_EVENT_SORTING_DONE,
                    (moved, errors, skipped, duplicates, dry_run),
                )
            )
        except Exception as e:
            logger.error("Критическая ошибка при обработке: %s", e)
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_SORTING_DONE, (0, 1, 0, 0, dry_run))
            )

    def _sorting_done(self, moved: int, errors: int, skipped: int, duplicates: int, dry_run: bool):
        """Обработчик завершения сортировки."""
        self._release_sort_lock()
        if self._closing:
            self._finish_close_when_idle()
            return
        self.progress_bar.set(1.0)
        self.set_gui_state("normal")

        if dry_run:
            messagebox.showinfo(
                "Анализ завершен",
                f"Результаты предварительного анализа:\n\n"
                f"Будет перемещено файлов: {moved}\n"
                f"Дубликатов (планируется переместить в карантин): {duplicates}\n"
                f"Пропущено: {skipped}\n"
                f"Ошибок моделирования: {errors}\n\n"
                f"Детали смотрите в журнале операций.",
            )
        else:
            if self.cancel_event.is_set():
                messagebox.showinfo("Отменено", "Сортировка была отменена пользователем.")
            elif errors > 0:
                messagebox.showwarning(
                    "Сортировка с ошибками",
                    f"Перемещено: {moved}\n"
                    f"Дубликатов перемещено в карантин: {duplicates}\n"
                    f"Ошибок: {errors}\n"
                    f"Пропущено: {skipped}\n\n"
                    f"Подробности в журнале операций.",
                )
            elif moved > 0:
                messagebox.showinfo(
                    "Успех",
                    f"Сортировка завершена!\n"
                    f"Перемещено файлов: {moved}\n"
                    f"Дубликатов перемещено в карантин: {duplicates}\n"
                    f"Пропущено: {skipped}",
                )
            else:
                messagebox.showinfo("Результат", "В папке уже идеальный порядок!")

    def start_undo_thread(self):
        """Запускает откат сортировки в фоновом потоке."""
        path = self.entry_path.get()
        if not path or not os.path.isdir(path) or is_reparse_point(path):
            messagebox.showwarning("Внимание", "Выберите обычную папку без symlink/reparse point.")
            return

        log_path = os.path.join(path, "sort_log.json")
        if not os.path.exists(log_path):
            messagebox.showinfo(
                "Инфо",
                "История сортировки (sort_log.json) не найдена. Откат невозможен.",
            )
            return

        if not messagebox.askyesno(
            "Подтверждение отката", "Вы действительно хотите вернуть файлы на свои места?"
        ):
            return

        if not self._try_acquire_sort_lock():
            return

        self.set_gui_state("disabled")
        self.progress_bar.configure(mode="indeterminate")
        self.progress_bar.start()

        self._start_worker(self._run_undo, (path,))

    def _run_undo(self, path: str):
        """Запускает откат и обновляет UI."""
        try:
            undone, errors = undo_sorting(path)
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_UNDO_DONE, (undone, errors))
            )
        except Exception as e:
            logger.error("Критическая ошибка при отмене сортировки: %s", e)
            self._ui_event_dispatcher.publish(
                UIEvent(UI_EVENT_UNDO_DONE, (0, 1))
            )

    def _undo_done(self, undone: int, errors: int):
        """Обработчик завершения отката."""
        self._release_sort_lock()
        if self._closing:
            self._finish_close_when_idle()
            return
        self.progress_bar.stop()
        self.progress_bar.set(0.0)
        self.set_gui_state("normal")

        if errors > 0:
            messagebox.showwarning(
                "Откат завершен с ошибками",
                f"Успешно возвращено файлов: {undone}\n"
                f"Ошибок перемещения: {errors}\n\n"
                f"Детали смотрите в журнале операций.",
            )
        elif undone > 0:
            messagebox.showinfo(
                "Успех",
                f"Откат сортировки успешно завершен!\n"
                f"Возвращено файлов на исходные места: {undone}",
            )
        else:
            messagebox.showinfo("Результат", "Файлы для отмены не найдены.")

    def toggle_monitoring(self):
        """Включает/выключает фоновое слежение за папкой."""
        path = self.entry_path.get()

        if not path or not os.path.isdir(path) or is_reparse_point(path):
            messagebox.showwarning("Внимание", "Выберите обычную папку без symlink/reparse point.")
            return

        if not self.poll_monitor.is_monitoring and not self.watchdog_monitor.is_monitoring:
            # Включаем
            config = get_config()
            use_watchdog = config.get("monitoring", {}).get("use_watchdog", False)

            if use_watchdog and self.watchdog_monitor.is_available:
                self.watchdog_monitor.start(path)
                self._use_watchdog = True
                logger.info("Запущен watchdog мониторинг для: %s", path)
            else:
                interval = config.get("monitoring", {}).get("poll_interval_ms", 5000)
                self.poll_monitor.start(path, interval)
                self._use_watchdog = False
                logger.info("Запущен polling мониторинг для: %s (интервал: %d мс)", path, interval)

            self.btn_monitor.configure(
                text="⏹ Стоп",
                fg_color="#e74c3c",
                hover_color="#c0392b",
            )
            self.entry_path.configure(state="disabled")
            self.btn_browse.configure(state="disabled")
            self.btn_analyze.configure(state="disabled")
            self.btn_start.configure(state="disabled")
            self.btn_undo.configure(state="disabled")
        else:
            # Выключаем
            if self._use_watchdog:
                self.watchdog_monitor.stop()
            else:
                self.poll_monitor.stop()

            self.btn_monitor.configure(
                text="👁 Слежение",
                fg_color="#3498db",
                hover_color="#2980b9",
            )
            self.entry_path.configure(state="normal")
            self.btn_browse.configure(state="normal")
            self.btn_analyze.configure(state="normal")
            self.btn_start.configure(state="normal")
            self.btn_undo.configure(state="normal")

    def _auto_sort_callback(self, path: str):
        """Callback для авто-слежения. Запускает сортировку без UI."""
        try:
            sort_directory(
                path,
                silent=True,
                dry_run=False,
                cancel_flag=self.cancel_event,
            )
        except Exception as e:
            logger.error("Ошибка в авто-слежении: %s", e)
