"""Analysis screen. Current engine contract is summary-only, not per-file rows."""

import customtkinter as ctk

from gui.components.metric_card import MetricCard
from gui.components.responsive_grid import bind_responsive_metric_grid, bind_responsive_wraplength
from gui.components.surface_card import SurfaceCard
from gui.theme.tokens import COLORS, make_font
from gui.views.base import BaseView


class AnalysisView(BaseView):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.summary = SurfaceCard(self)
        self.summary.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 16))
        self.summary.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.summary, text="ПОСЛЕДНИЙ РЕЗУЛЬТАТ АНАЛИЗА", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
        grid = ctk.CTkFrame(self.summary, fg_color="transparent")
        grid.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 14))
        self.cards = {
            "planned": MetricCard(grid, "К перемещению", "—", "Последний dry-run"),
            "duplicates": MetricCard(grid, "Дубликаты", "—", "Карантин при сортировке"),
            "skipped": MetricCard(grid, "Пропущено", "—", "По правилам защиты"),
            "errors": MetricCard(grid, "Ошибки", "—", "Ошибки моделирования"),
        }
        bind_responsive_metric_grid(grid, list(self.cards.values()))
        self.run_button = ctk.CTkButton(
            self.summary, text="Повторить анализ", height=38,
            command=self.app.start_analysis_thread,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], font=make_font("body", "bold"),
        )
        self.run_button.grid(row=2, column=0, sticky="w", padx=16, pady=(0, 16))

        note = SurfaceCard(self)
        note.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 16))
        ctk.CTkLabel(
            note, text="ГРАНИЦЫ ТЕКУЩЕГО PREVIEW", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 6))
        self.preview_note = ctk.CTkLabel(
            note,
            text=(
                "Текущий движок возвращает четыре итоговых счётчика и пишет подробности в журнал. "
                "Структурированной построчной таблицы назначений пока нет. Этот экран не имитирует "
                "данные, которых сервис ещё не предоставляет."
            ),
            wraplength=760, justify="left", anchor="w",
            text_color=COLORS["text"], font=make_font("body"),
        )
        self.preview_note.pack(fill="x", padx=16, pady=(0, 14))
        bind_responsive_wraplength(self.preview_note, note, horizontal_padding=32)
        self.state_label = ctk.CTkLabel(
            self, text="Ожидание анализа.", anchor="w", justify="left", wraplength=720,
            text_color=COLORS["text_secondary"], font=make_font("body"),
        )
        self.state_label.grid(row=4, column=0, sticky="ew", padx=24, pady=(0, 20))
        bind_responsive_wraplength(self.state_label, self, horizontal_padding=48)

    def refresh(self):
        result = self.app.last_result
        if result and result.get("dry_run"):
            self.cards["planned"].set_value(str(result["moved"]), "Планируется переместить")
            self.cards["duplicates"].set_value(str(result["duplicates"]))
            self.cards["skipped"].set_value(str(result["skipped"]))
            self.cards["errors"].set_value(str(result["errors"]))
            self.state_label.configure(text=self.app.last_status_text)
        else:
            self.state_label.configure(text="Анализ ещё не запускался для выбранной папки.")
        valid = self.app.is_selected_path_valid
        self.run_button.configure(
            state="normal" if valid and not self.app.sorting_in_progress and not self.app.is_monitoring else "disabled"
        )
