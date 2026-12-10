"""Monitoring controls for explicit Polling/Watchdog mode and lifecycle state."""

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
            card, text="СОСТОЯНИЕ МОНИТОРИНГА", anchor="w",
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

        ctk.CTkLabel(
            card, text="РЕЖИМ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", padx=18, pady=(0, 6))
        self.mode_option = ctk.CTkOptionMenu(
            card, values=["Polling", "Watchdog"],
            command=self.app.set_monitor_mode,
            width=200, height=36, font=make_font("body"),
            fg_color=COLORS["surface_alt"], button_color=COLORS["surface_alt"],
            button_hover_color=COLORS["border"], text_color=COLORS["text"],
        )
        self.mode_option.pack(anchor="w", padx=18, pady=(0, 14))

        self.toggle_button = ctk.CTkButton(
            card, text="Запустить мониторинг", height=40,
            command=self.app.toggle_monitoring,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], font=make_font("body", "bold"),
        )
        self.toggle_button.pack(anchor="w", padx=18, pady=(0, 16))
        self.scope_note = ctk.CTkLabel(
            self,
            text=(
                "Polling периодически сравнивает метаданные файлов верхнего уровня. "
                "Watchdog реагирует на события файловой системы в одной выбранной папке. "
                "При недоступности Watchdog приложение не переключается на Polling молча."
            ),
            wraplength=760, justify="left", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("body"),
        )
        self.scope_note.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 20))
        bind_responsive_wraplength(self.scope_note, self, horizontal_padding=48)

    def refresh(self):
        state = self.app.monitor_state
        colors = {
            "Stopped": COLORS["text"],
            "Starting": COLORS["warning"],
            "Running": COLORS["success"],
            "Stopping": COLORS["warning"],
            "Failed": COLORS["error"],
        }
        self.status.configure(
            text=self.app.monitor_status_text,
            text_color=colors.get(state, COLORS["text"]),
        )
        self.detail.configure(text=self.app.monitor_detail_text)
        self.mode_option.set(self.app.requested_monitor_mode)
        transitioning = state in {"Starting", "Stopping"}
        self.mode_option.configure(
            state="disabled" if transitioning or self.app.sorting_in_progress else "normal"
        )

        active = state == "Running"
        residual = state == "Failed" and self.app.monitor_active_mode is not None
        if state == "Starting":
            button_text = "Запуск мониторинга…"
        elif state == "Stopping":
            button_text = "Остановка мониторинга…"
        elif active:
            button_text = "Остановить мониторинг"
        elif residual:
            button_text = "Повторить остановку"
        elif state == "Failed":
            button_text = "Повторить запуск"
        else:
            button_text = "Запустить мониторинг"

        can_start = self.app.is_selected_path_valid and not self.app.sorting_in_progress
        button_enabled = (
            active or residual or (
                not transitioning and can_start and state in {"Stopped", "Failed"}
            )
        )
        self.toggle_button.configure(
            text=button_text,
            state="normal" if button_enabled else "disabled",
            fg_color=COLORS["surface_alt"] if active or residual else COLORS["accent"],
            text_color=COLORS["text"] if active or residual else COLORS["on_accent"],
        )
