"""Dashboard: selected workspace, primary analysis action and authoritative status."""

import os
import customtkinter as ctk

from core.path_utils import is_reparse_point
from gui.components.metric_card import MetricCard
from gui.components.responsive_grid import bind_responsive_metric_grid, bind_responsive_wraplength
from gui.components.surface_card import SurfaceCard
from gui.theme.tokens import COLORS, RADIUS, make_font
from gui.views.base import BaseView


class DashboardView(BaseView):
    def __init__(self, master, app):
        super().__init__(master, app)

        self.folder_card = SurfaceCard(self)
        self.folder_card.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 16))
        self.folder_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.folder_card, text="РАБОЧАЯ ПАПКА", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="ew", padx=18, pady=(16, 6))
        self.path_entry = ctk.CTkEntry(
            self.folder_card, height=40, corner_radius=RADIUS["control"],
            placeholder_text="Выберите папку для анализа и сортировки",
            font=make_font("body"),
        )
        self.path_entry.grid(row=1, column=0, sticky="ew", padx=(18, 8), pady=(0, 16))
        self.path_entry.bind("<KeyRelease>", lambda _event: self.app.on_path_changed())
        self.browse_button = ctk.CTkButton(
            self.folder_card, text="Обзор", width=100, height=40,
            command=self.app.select_folder, font=make_font("body"),
            fg_color=COLORS["surface_alt"], hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"], border_width=1, border_color=COLORS["border"],
            corner_radius=RADIUS["control"],
        )
        self.browse_button.grid(row=1, column=1, sticky="e", padx=(0, 18), pady=(0, 16))
        self.app.entry_path = self.path_entry
        self.app.btn_browse = self.browse_button

        self.action_card = SurfaceCard(self)
        self.action_card.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 16))
        self.action_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.action_card, text="СЛЕДУЮЩИЙ ШАГ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 4))
        self.action_description = ctk.CTkLabel(
            self.action_card,
            text="Сначала анализ. Файлы не перемещаются до отдельного запуска сортировки.",
            anchor="w", justify="left", wraplength=720,
            text_color=COLORS["text"], font=make_font("body"),
        )
        self.action_description.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 12))
        bind_responsive_wraplength(self.action_description, self.action_card)
        self.analyze_button = ctk.CTkButton(
            self.action_card, text="Запустить анализ", height=40,
            command=self._start_analysis,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], corner_radius=RADIUS["control"],
            font=make_font("body", "bold"),
        )
        self.analyze_button.grid(row=2, column=0, sticky="w", padx=18, pady=(0, 16))

        metric_grid = ctk.CTkFrame(self, fg_color="transparent")
        metric_grid.grid(row=4, column=0, sticky="ew", padx=24, pady=(0, 16))
        self.metrics = {
            "files": MetricCard(metric_grid, "Файлы", "—", "Последний проход"),
            "duplicates": MetricCard(metric_grid, "Дубликаты", "—", "Карантин, не удаление"),
            "errors": MetricCard(metric_grid, "Ошибки", "—", "Последний проход"),
            "speed": MetricCard(metric_grid, "Скорость", "—", "Файлов в секунду"),
        }
        bind_responsive_metric_grid(metric_grid, list(self.metrics.values()))
        self.app.stats_labels = {
            "files": self.metrics["files"].value_label,
            "duplicates": self.metrics["duplicates"].value_label,
            "errors": self.metrics["errors"].value_label,
            "speed": self.metrics["speed"].value_label,
        }

        status_grid = ctk.CTkFrame(self, fg_color="transparent")
        status_grid.grid(row=5, column=0, sticky="ew", padx=24, pady=(0, 16))
        status_grid.grid_columnconfigure((0, 1), weight=1, uniform="dashboard-status")
        self.protection_card = SurfaceCard(status_grid)
        self.protection_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.monitor_card = SurfaceCard(status_grid)
        self.monitor_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        ctk.CTkLabel(
            self.protection_card, text="PROJECT PROTECTION",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))
        self.protection_value = ctk.CTkLabel(
            self.protection_card, text="Активна",
            text_color=COLORS["success"], font=make_font("section", "bold"),
        )
        self.protection_value.pack(anchor="w", padx=16)
        self.protection_detail = ctk.CTkLabel(
            self.protection_card, text="Проверка признаков проектов включена.",
            anchor="w", justify="left", wraplength=260,
            text_color=COLORS["text_secondary"], font=make_font("caption"),
        )
        self.protection_detail.pack(fill="x", padx=16, pady=(4, 14))
        bind_responsive_wraplength(self.protection_detail, self.protection_card, horizontal_padding=32)
        ctk.CTkLabel(
            self.monitor_card, text="АВТОМАТИЧЕСКИЙ МОНИТОРИНГ",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))
        self.monitor_value = ctk.CTkLabel(
            self.monitor_card, text="Остановлен",
            text_color=COLORS["text"], font=make_font("section", "bold"),
        )
        self.monitor_value.pack(anchor="w", padx=16)
        self.monitor_detail = ctk.CTkLabel(
            self.monitor_card, text="Запуск доступен на экране «Мониторинг».",
            anchor="w", justify="left", wraplength=260,
            text_color=COLORS["text_secondary"], font=make_font("caption"),
        )
        self.monitor_detail.pack(fill="x", padx=16, pady=(4, 14))
        bind_responsive_wraplength(self.monitor_detail, self.monitor_card, horizontal_padding=32)

        self.result_label = ctk.CTkLabel(
            self, text="Результаты появятся после первого анализа или сортировки.",
            anchor="w", justify="left", wraplength=720,
            text_color=COLORS["text_secondary"], font=make_font("caption"),
        )
        self.result_label.grid(row=6, column=0, sticky="ew", padx=24, pady=(0, 20))
        bind_responsive_wraplength(self.result_label, self, horizontal_padding=48)

    def _start_analysis(self):
        self.app.navigate("analysis")
        self.app.start_analysis_thread()

    def refresh(self):
        path = self.path_entry.get().strip()
        valid = bool(path and os.path.isdir(path) and not is_reparse_point(path))
        monitoring = self.app.is_monitoring
        busy = self.app.sorting_in_progress
        locked = busy or monitoring
        self.path_entry.configure(state="disabled" if locked else "normal")
        self.browse_button.configure(state="disabled" if locked else "normal")
        self.analyze_button.configure(state="normal" if valid and not locked else "disabled")

        protection_enabled = bool(self.app.get_config().get("protect_projects", True))
        self.protection_value.configure(
            text="Активна" if protection_enabled else "Отключена",
            text_color=COLORS["success"] if protection_enabled else COLORS["warning"],
        )
        self.monitor_value.configure(
            text=self.app.monitor_status_text,
            text_color=COLORS["success"] if monitoring else COLORS["text"],
        )
        self.monitor_detail.configure(text=self.app.monitor_detail_text)
        if not path:
            self.result_label.configure(text="Папка не выбрана. Выберите рабочий каталог, чтобы начать.")
        elif not valid:
            self.result_label.configure(text="Путь не существует или указывает на symlink/reparse point.")
        else:
            self.result_label.configure(text=self.app.last_status_text)
