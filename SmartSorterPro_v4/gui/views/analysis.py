"""Analysis screen backed by the immutable core SortPlan."""

import customtkinter as ctk

from gui.components.metric_card import MetricCard
from gui.components.responsive_grid import bind_responsive_metric_grid, bind_responsive_wraplength
from gui.components.surface_card import SurfaceCard
from gui.components.virtual_table import OUTCOME_LABELS, VirtualTable
from gui.theme.tokens import COLORS, make_font
from gui.views.base import BaseView


def analysis_summary_values(plan) -> dict[str, int]:
    """Expose counters directly from the authoritative plan summary."""
    summary = plan.summary
    return {
        "planned": summary.planned,
        "duplicates": summary.quarantined,
        "skipped": summary.skipped,
        "errors": summary.errors,
    }


def analysis_status_text(plan) -> str:
    """Describe terminal planning states without treating partial work as success."""
    return {
        "complete": "Анализ завершён. План готов к проверке.",
        "partial": "Анализ завершён частично. Ошибки отдельных файлов показаны в таблице.",
        "cancelled": "Анализ отменён. Неполный план не будет использован для сортировки.",
        "failed": "Не удалось выполнить анализ выбранной папки. Операция завершилась ошибкой; проверьте путь и доступ.",
    }.get(plan.status, "Состояние анализа неизвестно.")


class AnalysisView(BaseView):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._displayed_plan = None

        self.add_heading(
            "Анализ",
            "Проверьте решения сортировщика до перемещения файлов. Таблица использует готовый снимок плана.",
        )

        self.summary = SurfaceCard(self)
        self.summary.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 16))
        self.summary.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.summary, text="СВОДКА ПЛАНА", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
        grid = ctk.CTkFrame(self.summary, fg_color="transparent")
        grid.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 14))
        self.cards = {
            "planned": MetricCard(grid, "К перемещению", "—", "Обычные перемещения"),
            "duplicates": MetricCard(grid, "Дубликаты", "—", "Будут направлены в карантин"),
            "skipped": MetricCard(grid, "Пропущено", "—", "Защита и недоступные файлы"),
            "errors": MetricCard(grid, "Ошибки", "—", "Требуют проверки"),
        }
        bind_responsive_metric_grid(grid, list(self.cards.values()))

        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 10))
        controls.grid_columnconfigure(0, weight=1)
        self.search_entry = ctk.CTkEntry(
            controls,
            height=38,
            placeholder_text="Поиск по имени, категории, назначению или причине",
            font=make_font("body"),
        )
        self.search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.search_entry.bind("<KeyRelease>", self._on_search)
        self.run_button = ctk.CTkButton(
            controls,
            text="Повторить анализ",
            height=38,
            command=self.app.start_analysis_thread,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"],
            font=make_font("body", "bold"),
        )
        self.run_button.grid(row=0, column=1, sticky="e")
        self.row_count_label = ctk.CTkLabel(
            controls,
            text="Нет результатов",
            anchor="w",
            text_color=COLORS["text_secondary"],
            font=make_font("caption"),
        )
        self.row_count_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))

        self.table = VirtualTable(self, on_select=self._on_row_selected, height=360)
        self.table.grid(row=4, column=0, sticky="ew", padx=24, pady=(0, 12))
        self.table.set_empty_message("После анализа здесь появятся решения по файлам.")

        self.details = SurfaceCard(self)
        self.details.grid(row=5, column=0, sticky="ew", padx=24, pady=(0, 12))
        self.details.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.details, text="ДЕТАЛИ ВЫБРАННОЙ СТРОКИ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 4))
        self.detail_label = ctk.CTkLabel(
            self.details,
            text="Выберите строку, чтобы увидеть полные исходный и целевой пути.",
            anchor="w",
            justify="left",
            wraplength=760,
            text_color=COLORS["text"],
            font=make_font("caption"),
        )
        self.detail_label.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 12))
        bind_responsive_wraplength(self.detail_label, self.details, horizontal_padding=32)

        self.state_label = ctk.CTkLabel(
            self,
            text="Ожидание анализа.",
            anchor="w",
            justify="left",
            wraplength=720,
            text_color=COLORS["text_secondary"],
            font=make_font("body"),
        )
        self.state_label.grid(row=6, column=0, sticky="ew", padx=24, pady=(0, 20))
        bind_responsive_wraplength(self.state_label, self, horizontal_padding=48)

    def _on_search(self, _event=None):
        self.table.set_query(self.search_entry.get())
        self._update_row_count()

    def _update_row_count(self):
        plan = self._displayed_plan
        if plan is None:
            self.row_count_label.configure(text="Нет результатов")
            return
        total = len(plan.rows)
        visible = len(self.table.rows)
        if self.search_entry.get().strip():
            label = f"Показано {visible:,} из {total:,} строк"
        else:
            label = f"Строк в плане: {total:,}"
        self.row_count_label.configure(text=label.replace(",", " "))

    def _on_row_selected(self, row):
        if row is None:
            self.detail_label.configure(
                text="Выберите строку, чтобы увидеть полные исходный и целевой пути."
            )
            return
        details = [
            f"Файл: {row.source_name}",
            f"Исходный путь: {row.source_path}",
            f"Категория: {row.category or '—'}",
            f"Назначение: {row.destination_path or '—'}",
            f"Решение: {OUTCOME_LABELS.get(row.outcome, row.outcome)}",
            f"Причина: {row.reason or '—'}",
        ]
        if row.error:
            details.append(f"Ошибка: {row.error}")
        self.detail_label.configure(text="\n".join(details))

    def focus_search(self) -> None:
        """Move keyboard focus to the Analysis filter field."""
        self.search_entry.focus_set()

    def refresh(self):
        plan = self.app.last_sort_plan_for_selected_path
        if plan is not self._displayed_plan:
            self._displayed_plan = plan
            if plan is None:
                self.table.set_rows(())
                self.table.set_empty_message(
                    "После анализа здесь появятся решения по файлам."
                )
                self.row_count_label.configure(text="Нет результатов")
                self.detail_label.configure(
                    text="Выберите строку, чтобы увидеть полные исходный и целевой пути."
                )
            else:
                self.table.set_rows(plan.rows, root_path=plan.root_path)
                if plan.status == "failed":
                    self.table.set_empty_message(
                        plan.errors[0] if plan.errors else "Анализ завершился ошибкой."
                    )
                elif plan.status == "cancelled":
                    self.table.set_empty_message(
                        "Анализ отменён. Показаны только решения, успевшие сформироваться."
                    )
                elif not plan.rows:
                    self.table.set_empty_message(
                        "Нет строк для отображения. Файлы могли быть исключены правилами."
                    )
                self._update_row_count()

        if plan is not None:
            values = analysis_summary_values(plan)
            for key, value in values.items():
                self.cards[key].set_value(str(value))
            self.state_label.configure(text=analysis_status_text(plan))
        else:
            for card in self.cards.values():
                card.set_value("—")
            self.state_label.configure(
                text="Анализ ещё не запускался для выбранной папки."
            )

        self.table.refresh_theme()
        valid = self.app.is_selected_path_valid
        self.run_button.configure(
            state=(
                "normal"
                if valid and not self.app.sorting_in_progress and not self.app.is_monitoring
                else "disabled"
            )
        )
