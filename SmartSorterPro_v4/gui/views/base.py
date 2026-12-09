"""Shared base for scrollable application views."""

import customtkinter as ctk

from gui.theme.tokens import COLORS, CONTENT_PADDING, make_font


class BaseView(ctk.CTkScrollableFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color=COLORS["app"], corner_radius=0)
        self.app = app
        self.grid_columnconfigure(0, weight=1)

    def add_heading(self, title: str, subtitle: str) -> None:
        ctk.CTkLabel(
            self, text=title, anchor="w", text_color=COLORS["text"],
            font=make_font("page", "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=CONTENT_PADDING, pady=(8, 4))
        ctk.CTkLabel(
            self, text=subtitle, anchor="w", justify="left",
            text_color=COLORS["text_secondary"], font=make_font("body"),
        ).grid(row=1, column=0, sticky="ew", padx=CONTENT_PADDING, pady=(0, 20))

    def refresh(self) -> None:
        """Refresh derived state. Subclasses override when necessary."""
