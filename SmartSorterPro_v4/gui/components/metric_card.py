"""Compact metric card with an authoritative value label."""

import customtkinter as ctk

from gui.components.surface_card import SurfaceCard
from gui.theme.tokens import COLORS, SPACE, make_font


class MetricCard(SurfaceCard):
    def __init__(self, master, title: str, value: str = "—", detail: str = ""):
        super().__init__(master)
        self.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self, text=title.upper(), anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 4))
        self.value_label = ctk.CTkLabel(
            self, text=value, anchor="w", text_color=COLORS["text"],
            font=make_font("page", "bold"),
        )
        self.value_label.grid(row=1, column=0, sticky="ew", padx=14, pady=SPACE["xs"])
        self.detail_label = ctk.CTkLabel(
            self, text=detail, anchor="w", text_color=COLORS["text_secondary"],
            font=make_font("caption"),
        )
        self.detail_label.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 12))

    def set_value(self, value: str, detail: str | None = None) -> None:
        self.value_label.configure(text=value)
        if detail is not None:
            self.detail_label.configure(text=detail)
