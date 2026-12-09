"""Reusable neutral surface panel."""

import customtkinter as ctk

from gui.theme.tokens import COLORS, RADIUS


class SurfaceCard(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(
            master,
            fg_color=COLORS["surface"],
            border_color=COLORS["border"],
            border_width=1,
            corner_radius=RADIUS["card"],
            **kwargs,
        )
