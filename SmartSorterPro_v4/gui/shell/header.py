"""Workspace page header."""

import customtkinter as ctk

from gui.components.responsive_grid import bind_responsive_wraplength
from gui.theme.tokens import COLORS, make_font


class AppHeader(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent", corner_radius=0)
        self.grid_columnconfigure(0, weight=1)
        self.title = ctk.CTkLabel(
            self, text="Обзор", anchor="w",
            text_color=COLORS["text"], font=make_font("page", "bold"),
        )
        self.title.grid(row=0, column=0, sticky="ew")
        self.subtitle = ctk.CTkLabel(
            self, text="", anchor="w", justify="left", wraplength=520,
            text_color=COLORS["text_secondary"], font=make_font("body"),
        )
        self.subtitle.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        bind_responsive_wraplength(self.subtitle, self, horizontal_padding=130)
        self.status = ctk.CTkLabel(
            self, text="ГОТОВО", height=28, corner_radius=8,
            fg_color=COLORS["surface_alt"], text_color=COLORS["text_secondary"],
            font=make_font("caption", "bold"),
        )
        self.status.grid(row=0, column=1, rowspan=2, sticky="e", padx=(16, 0))

    def set_page(self, title: str, subtitle: str) -> None:
        self.title.configure(text=title)
        self.subtitle.configure(text=subtitle)

    def set_status(self, text: str, color=None) -> None:
        self.status.configure(text=text, text_color=color or COLORS["text_secondary"])
