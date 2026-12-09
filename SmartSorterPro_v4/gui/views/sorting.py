"""Sorting controls, progress and bounded operation log."""

import customtkinter as ctk

from gui.components.surface_card import SurfaceCard
from gui.components.responsive_grid import bind_responsive_wraplength
from gui.theme.tokens import COLORS, RADIUS, make_font
from gui.views.base import BaseView


def operation_can_be_cancelled(operation_state: str, cancel_requested: bool) -> bool:
    """Only manual sort and dry-run analysis support cooperative cancellation."""
    return operation_state in {"Sorting", "Scanning"} and not cancel_requested


class SortingView(BaseView):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.operation_card = SurfaceCard(self)
        self.operation_card.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 16))
        self.operation_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.operation_card, text="ТЕКУЩАЯ ОПЕРАЦИЯ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 4))
        self.path_label = ctk.CTkLabel(
            self.operation_card, text="Папка не выбрана", anchor="w",
            text_color=COLORS["text"], font=make_font("body"), wraplength=720,
            justify="left",
        )
        self.path_label.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 14))
        bind_responsive_wraplength(self.path_label, self.operation_card, horizontal_padding=32)
        self.state_label = ctk.CTkLabel(
            self.operation_card, text="Готово к запуску",
            text_color=COLORS["text_secondary"], font=make_font("section", "bold"),
        )
        self.state_label.grid(row=2, column=0, sticky="w", padx=16, pady=(0, 10))
        self.progress_bar = ctk.CTkProgressBar(
            self.operation_card, height=10, progress_color=COLORS["accent"],
            fg_color=COLORS["track"], corner_radius=RADIUS["control"],
        )
        self.progress_bar.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 16))
        self.progress_bar.set(0)
        self.app.progress_bar = self.progress_bar

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 16))
        self.start_button = ctk.CTkButton(
            actions, text="Начать сортировку", height=40,
            command=self.app.start_sorting_thread,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], font=make_font("body", "bold"),
        )
        self.start_button.pack(side="left")
        self.cancel_button = ctk.CTkButton(
            actions, text="Запросить отмену", height=40,
            command=self.app.cancel_sorting,
            fg_color=COLORS["surface_alt"], hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"], border_color=COLORS["border"], border_width=1,
            font=make_font("body"),
        )
        self.cancel_button.pack(side="left", padx=(8, 0))

        log_card = SurfaceCard(self)
        log_card.grid(row=4, column=0, sticky="nsew", padx=24, pady=(0, 20))
        log_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            log_card, text="ЖУРНАЛ ОПЕРАЦИЙ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 8))
        self.log_textbox = ctk.CTkTextbox(
            log_card, height=240, wrap="word", state="disabled",
            fg_color=COLORS["log_bg"], text_color=COLORS["text"],
            border_color=COLORS["border"], border_width=1,
            font=ctk.CTkFont(family="Consolas", size=12),
        )
        self.log_textbox.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 14))
        self.app.textbox_logs = self.log_textbox

    def append_messages(self, messages: list[str]) -> None:
        if not messages:
            return
        try:
            self.log_textbox.configure(state="normal")
            self.log_textbox.insert("end", "\n".join(messages) + "\n")
            line_count = int(self.log_textbox.index("end-1c").split(".")[0])
            if line_count > 1000:
                self.log_textbox.delete("1.0", f"{line_count - 1000}.0")
            self.log_textbox.see("end")
            self.log_textbox.configure(state="disabled")
        except Exception:
            return

    def refresh(self):
        self.path_label.configure(text=self.app.selected_path_display)
        self.state_label.configure(text=self.app.operation_status_text)
        busy = self.app.sorting_in_progress
        allowed = self.app.is_selected_path_valid and not busy and not self.app.is_monitoring
        self.start_button.configure(state="normal" if allowed else "disabled")
        self.cancel_button.configure(
            state="normal" if operation_can_be_cancelled(
                self.app.operation_state, self.app.cancel_event.is_set()
            ) else "disabled"
        )
