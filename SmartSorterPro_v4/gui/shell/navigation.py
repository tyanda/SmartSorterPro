"""Persistent left navigation."""

import customtkinter as ctk

from gui.theme.tokens import COLORS, NAV_WIDTH, make_font
from gui.views import VIEW_METADATA


class Navigation(ctk.CTkFrame):
    def __init__(self, master, on_navigate, version: str):
        super().__init__(
            master, width=NAV_WIDTH, corner_radius=0,
            fg_color=COLORS["surface"], border_width=0,
        )
        self.grid_propagate(False)
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.buttons = {}

        brand = ctk.CTkFrame(self, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=18, pady=(22, 26))
        ctk.CTkLabel(
            brand, text="SS", width=38, height=38, corner_radius=10,
            fg_color=COLORS["accent"], text_color=COLORS["on_accent"],
            font=make_font("body_large", "bold"),
        ).pack(side="left")
        brand_text = ctk.CTkFrame(brand, fg_color="transparent")
        brand_text.pack(side="left", padx=(10, 0))
        ctk.CTkLabel(
            brand_text, text="SmartSorterPro", anchor="w",
            text_color=COLORS["text"], font=make_font("body_large", "bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand_text, text="NEXUS WORKSPACE", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkLabel(
            self, text="РАБОЧЕЕ ПРОСТРАНСТВО", anchor="w",
            text_color=COLORS["text_muted"], font=make_font("caption", "bold"),
        ).grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 10))

        nav_area = ctk.CTkFrame(self, fg_color="transparent")
        nav_area.grid(row=2, column=0, sticky="nsew", padx=10)
        nav_area.grid_columnconfigure(0, weight=1)
        for index, (view_id, label, _title, _description) in enumerate(VIEW_METADATA):
            button = ctk.CTkButton(
                nav_area, text=label, anchor="w", height=40,
                corner_radius=8, border_width=0,
                fg_color="transparent", hover_color=COLORS["surface_hover"],
                text_color=COLORS["text_secondary"], font=make_font("body"),
                command=lambda key=view_id: on_navigate(key),
            )
            button.grid(row=index, column=0, sticky="ew", pady=2)
            self.buttons[view_id] = button

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=3, column=0, sticky="ew", padx=20, pady=(12, 18))
        ctk.CTkFrame(footer, height=1, fg_color=COLORS["border"]).pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(
            footer, text=f"Версия {version}", anchor="w",
            text_color=COLORS["text_muted"], font=make_font("caption"),
        ).pack(anchor="w")

    def set_active(self, view_id: str) -> None:
        for key, button in self.buttons.items():
            selected = key == view_id
            button.configure(
                fg_color=COLORS["surface_alt"] if selected else "transparent",
                text_color=COLORS["text"] if selected else COLORS["text_secondary"],
                border_width=2 if selected else 0,
                border_color=COLORS["accent"],
            )
