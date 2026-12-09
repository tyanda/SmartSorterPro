"""Monitoring controls reflecting the active Polling or Watchdog implementation."""

import customtkinter as ctk

from gui.components.surface_card import SurfaceCard
from gui.components.responsive_grid import bind_responsive_wraplength
from gui.theme.tokens import COLORS, make_font
from gui.views.base import BaseView


class MonitoringView(BaseView):
    def __init__(self, master, app):
        super().__init__(master, app)
        card = SurfaceCard(self)
        card.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 16))
        ctk.CTkLabel(
            card, text="СОСТОЯНИЕ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 6))
        self.status = ctk.CTkLabel(
            card, text="Остановлен", text_color=COLORS["text"],
            font=make_font("section", "bold"),
        )
        self.status.pack(anchor="w", padx=18, pady=(0, 6))
        self.detail = ctk.CTkLabel(
            card, text="", anchor="w", justify="left", wraplength=760,
            text_color=COLORS["text_secondary"], font=make_font("body"),
        )
        self.detail.pack(fill="x", padx=18, pady=(0, 14))
        bind_responsive_wraplength(self.detail, card)
        self.toggle_button = ctk.CTkButton(
            card, text="Запустить мониторинг", height=40,
            command=self.app.toggle_monitoring,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], font=make_font("body", "bold"),
        )
        self.toggle_button.pack(anchor="w", padx=18, pady=(0, 16))
        self.scope_note = ctk.CTkLabel(
            self, text="Polling отслеживает изменения метаданных верхнего уровня. "
                       "Watchdog, если установлен и выбран в конфигурации, наблюдает за одной "
                       "папкой без рекурсивного обхода.",
            wraplength=760, justify="left", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("body"),
        )
        self.scope_note.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 20))
        bind_responsive_wraplength(self.scope_note, self, horizontal_padding=48)

    def refresh(self):
        running = self.app.is_monitoring
        mode = self.app.monitor_mode_text
        self.status.configure(
            text=f"Активен · {mode}" if running else "Остановлен",
            text_color=COLORS["success"] if running else COLORS["text"],
        )
        self.detail.configure(text=self.app.monitor_detail_text)
        can_start = self.app.is_selected_path_valid and not self.app.sorting_in_progress
        self.toggle_button.configure(
            text="Остановить мониторинг" if running else "Запустить мониторинг",
            state="normal" if running or can_start else "disabled",
            fg_color=COLORS["surface_alt"] if running else COLORS["accent"],
            text_color=COLORS["text"] if running else COLORS["on_accent"],
        )
