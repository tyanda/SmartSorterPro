"""Read-only global archive of completed SmartSorterPro operations."""

from datetime import datetime
import math
import os

import customtkinter as ctk

from core.operation_history import (
    HistoryArchiveReadError,
    default_history_path,
    read_operation_history,
)
from gui.components.responsive_grid import bind_responsive_wraplength
from gui.components.surface_card import SurfaceCard
from gui.theme.tokens import COLORS, make_font
from gui.views.base import BaseView

OPERATION_LABELS = {
    "analysis": "Предварительный анализ",
    "sort": "Сортировка",
    "undo": "Восстановление",
}
STATUS_LABELS = {
    "completed": "Завершено",
    "cancelled": "Отменено",
    "partially_completed": "Частично",
    "failed": "Ошибка",
}
TRIGGER_LABELS = {
    "manual": "Вручную",
    "monitoring": "Автоматически · мониторинг",
}
TYPE_FILTERS = {
    "Все операции": None,
    "Анализ": "analysis",
    "Сортировка": "sort",
    "Undo": "undo",
}
STATUS_FILTERS = {
    "Все статусы": None,
    "Завершено": "completed",
    "Отменено": "cancelled",
    "Частично": "partially_completed",
    "Ошибка": "failed",
}


def history_status_label(status: str) -> str:
    return STATUS_LABELS.get(status, "Неизвестный статус")


def history_operation_label(operation_type: str) -> str:
    return OPERATION_LABELS.get(operation_type, "Операция")


def history_record_summary(record) -> str:
    """Format aggregate counts only; never expose per-file metadata."""
    labels = (
        ("planned", "К перемещению"),
        ("moved", "Перемещено"),
        ("restored", "Восстановлено"),
        ("duplicates", "Дубликаты"),
        ("skipped", "Пропущено"),
        ("errors", "Ошибки"),
    )
    parts = [
        f"{label}: {getattr(record, field_name)}"
        for field_name, label in labels
        if getattr(record, field_name) is not None
    ]
    if record.duration_ms is not None:
        parts.append(f"Время: {record.duration_ms / 1000:.1f} с")
    return " · ".join(parts) if parts else "Агрегированные счётчики не указаны"


def filter_history_records(
    records,
    query: str = "",
    operation_type: str | None = None,
    status: str | None = None,
):
    """Filter the already-loaded archive in memory; preserve its newest-first order."""
    normalized_query = str(query or "").strip().casefold()
    filtered = []
    for record in records:
        if operation_type and record.operation_type != operation_type:
            continue
        if status and record.status != status:
            continue
        if normalized_query:
            searchable = " ".join(
                (
                    history_operation_label(record.operation_type),
                    record.operation_type,
                    history_status_label(record.status),
                    record.status,
                    TRIGGER_LABELS.get(record.trigger, record.trigger),
                    record.trigger,
                    record.selected_folder,
                    record.completed_at,
                    history_record_summary(record),
                )
            ).casefold()
            if normalized_query not in searchable:
                continue
        filtered.append(record)
    return tuple(filtered)


def _archive_signature(path: str):
    try:
        stat = os.stat(path)
        return stat.st_mtime_ns, stat.st_size
    except FileNotFoundError:
        return None
    except OSError as exc:
        return "unavailable", exc.errno


def _timestamp_label(value: str) -> str:
    try:
        normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
        parsed = datetime.fromisoformat(normalized)
        return parsed.astimezone().strftime("%d.%m.%Y %H:%M:%S")
    except (TypeError, ValueError, OverflowError):
        return value


def _status_color(status: str) -> str:
    if status == "completed":
        return COLORS["success"]
    if status in {"cancelled", "partially_completed"}:
        return COLORS["warning"]
    if status == "failed":
        return COLORS["error"]
    return COLORS["text_secondary"]


class HistoryView(BaseView):
    """Read-only archive, deliberately separate from the folder-local Undo journal."""

    def __init__(self, master, app):
        super().__init__(master, app)
        self.page_size = 25
        self.page = 0
        self._records = ()
        self._filtered_records = ()
        self._read_error = None
        self._cache_signature = object()

        self.add_heading(
            "История операций",
            "Глобальный архив завершённых анализов, сортировок и восстановлений. "
            "Это справочная история, а не источник данных для Undo.",
        )

        filters = SurfaceCard(self)
        filters.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 10))
        filters.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            filters,
            height=38,
            placeholder_text="Поиск по папке, операции, статусу или времени…",
            font=make_font("body"),
        )
        self.search_entry.grid(row=0, column=0, sticky="ew", padx=(14, 8), pady=14)
        self.search_entry.bind("<KeyRelease>", self._on_filters_changed)

        self.type_filter = ctk.CTkOptionMenu(
            filters,
            values=list(TYPE_FILTERS),
            width=142,
            height=38,
            command=self._on_filters_changed,
            font=make_font("caption"),
        )
        self.type_filter.grid(row=0, column=1, padx=8, pady=14)
        self.type_filter.set("Все операции")

        self.status_filter = ctk.CTkOptionMenu(
            filters,
            values=list(STATUS_FILTERS),
            width=132,
            height=38,
            command=self._on_filters_changed,
            font=make_font("caption"),
        )
        self.status_filter.grid(row=0, column=2, padx=8, pady=14)
        self.status_filter.set("Все статусы")

        self.refresh_button = ctk.CTkButton(
            filters,
            text="Обновить",
            width=94,
            height=38,
            command=lambda: self.refresh(force=True),
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=make_font("caption", "bold"),
        )
        self.refresh_button.grid(row=0, column=3, padx=(8, 14), pady=14)

        self.archive_label = ctk.CTkLabel(
            self,
            text="",
            anchor="w",
            text_color=COLORS["text_secondary"],
            font=make_font("caption"),
        )
        self.archive_label.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 8))

        self.records_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.records_frame.grid(row=4, column=0, sticky="ew", padx=24, pady=(0, 8))
        self.records_frame.grid_columnconfigure(0, weight=1)

        self.pagination = ctk.CTkFrame(self, fg_color="transparent")
        self.pagination.grid(row=5, column=0, sticky="ew", padx=24, pady=(4, 12))
        self.pagination.grid_columnconfigure(1, weight=1)
        self.previous_button = ctk.CTkButton(
            self.pagination,
            text="Назад",
            width=88,
            height=34,
            command=self._previous_page,
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=make_font("caption"),
        )
        self.previous_button.grid(row=0, column=0, sticky="w")
        self.page_label = ctk.CTkLabel(
            self.pagination,
            text="Страница 1 из 1",
            text_color=COLORS["text_secondary"],
            font=make_font("caption"),
        )
        self.page_label.grid(row=0, column=1)
        self.next_button = ctk.CTkButton(
            self.pagination,
            text="Вперёд",
            width=88,
            height=34,
            command=self._next_page,
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=make_font("caption"),
        )
        self.next_button.grid(row=0, column=2, sticky="e")

        self.scope_note = ctk.CTkLabel(
            self,
            text=(
                "Архив хранит только агрегированные сведения об операциях: без имён файлов, "
                "хешей и содержимого. Записи не используются для Undo и автоматически не удаляются."
            ),
            justify="left",
            anchor="w",
            wraplength=760,
            text_color=COLORS["text_secondary"],
            font=make_font("caption"),
        )
        self.scope_note.grid(row=6, column=0, sticky="ew", padx=24, pady=(0, 20))
        bind_responsive_wraplength(self.scope_note, self, horizontal_padding=48)

    def refresh(self, force: bool = False):
        path = default_history_path()
        signature = _archive_signature(path)
        if not force and signature == self._cache_signature:
            return
        self._cache_signature = signature
        try:
            self._records = tuple(read_operation_history(path))
            self._read_error = None
        except HistoryArchiveReadError as exc:
            self._records = ()
            self._read_error = str(exc)
        self._apply_filters(reset_page=True)
        self.archive_label.configure(
            text=f"Архив: {path} · Записей: {len(self._records):,}".replace(",", " ")
        )

    def _on_filters_changed(self, _value=None):
        self._apply_filters(reset_page=True)

    def _apply_filters(self, reset_page: bool = False):
        if reset_page:
            self.page = 0
        selected_type = TYPE_FILTERS.get(self.type_filter.get())
        selected_status = STATUS_FILTERS.get(self.status_filter.get())
        self._filtered_records = filter_history_records(
            self._records,
            query=self.search_entry.get(),
            operation_type=selected_type,
            status=selected_status,
        )
        page_count = max(1, math.ceil(len(self._filtered_records) / self.page_size))
        self.page = min(self.page, page_count - 1)
        self._render_page()

    def _previous_page(self):
        if self.page > 0:
            self.page -= 1
            self._render_page()

    def _next_page(self):
        page_count = max(1, math.ceil(len(self._filtered_records) / self.page_size))
        if self.page + 1 < page_count:
            self.page += 1
            self._render_page()

    def _render_page(self):
        for child in self.records_frame.winfo_children():
            child.destroy()

        if self._read_error:
            message = (
                "Не удалось прочитать архив истории. Операции приложения не затронуты. "
                "Проверьте доступ к файлу и нажмите «Обновить»."
            )
            color = COLORS["error"]
            records = ()
        elif not self._records:
            message = "История пока пуста. Записи появятся после первого завершённого действия."
            color = COLORS["text_secondary"]
            records = ()
        elif not self._filtered_records:
            message = "По заданным фильтрам записей не найдено."
            color = COLORS["text_secondary"]
            records = ()
        else:
            message = ""
            color = COLORS["text_secondary"]
            start = self.page * self.page_size
            records = self._filtered_records[start : start + self.page_size]

        if message:
            ctk.CTkLabel(
                self.records_frame,
                text=message,
                anchor="w",
                justify="left",
                text_color=color,
                font=make_font("body"),
            ).grid(row=0, column=0, sticky="ew", padx=16, pady=20)

        for index, record in enumerate(records):
            self._create_record_card(index, record)

        page_count = max(1, math.ceil(len(self._filtered_records) / self.page_size))
        self.page_label.configure(
            text=f"Страница {self.page + 1} из {page_count} · Записей: {len(self._filtered_records):,}".replace(",", " ")
        )
        self.previous_button.configure(state="normal" if self.page > 0 else "disabled")
        self.next_button.configure(
            state="normal" if self.page + 1 < page_count else "disabled"
        )

    def _create_record_card(self, index: int, record):
        card = SurfaceCard(self.records_frame)
        card.grid(row=index, column=0, sticky="ew", pady=(0, 8))
        card.grid_columnconfigure(0, weight=1)

        heading = ctk.CTkLabel(
            card,
            text=history_operation_label(record.operation_type),
            anchor="w",
            text_color=COLORS["text"],
            font=make_font("section", "bold"),
        )
        heading.grid(row=0, column=0, sticky="w", padx=(16, 8), pady=(12, 4))

        status = ctk.CTkLabel(
            card,
            text=history_status_label(record.status),
            anchor="e",
            text_color=_status_color(record.status),
            font=make_font("caption", "bold"),
        )
        status.grid(row=0, column=1, sticky="e", padx=(8, 16), pady=(12, 4))

        metadata = ctk.CTkLabel(
            card,
            text=(
                f"{TRIGGER_LABELS.get(record.trigger, record.trigger)}"
                f" · {_timestamp_label(record.completed_at)}"
            ),
            anchor="w",
            text_color=COLORS["text_secondary"],
            font=make_font("caption"),
        )
        metadata.grid(row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 4))

        folder = ctk.CTkLabel(
            card,
            text=f"Папка: {record.selected_folder}",
            anchor="w",
            justify="left",
            text_color=COLORS["text_secondary"],
            font=make_font("caption"),
        )
        folder.grid(row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 4))
        bind_responsive_wraplength(folder, card, horizontal_padding=36)

        summary = ctk.CTkLabel(
            card,
            text=history_record_summary(record),
            anchor="w",
            justify="left",
            text_color=COLORS["text"],
            font=make_font("body"),
        )
        summary.grid(row=3, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 12))
        bind_responsive_wraplength(summary, card, horizontal_padding=36)
