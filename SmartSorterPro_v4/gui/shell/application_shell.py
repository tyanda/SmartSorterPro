"""SmartSorterPro application shell: navigation, page header and view host."""

import customtkinter as ctk

from gui.shell.header import AppHeader
from gui.shell.navigation import Navigation
from gui.theme.tokens import COLORS, CONTENT_PADDING, SPACE


class ApplicationShell(ctk.CTkFrame):
    def __init__(self, master, on_navigate, version: str):
        super().__init__(master, fg_color=COLORS["app"], corner_radius=0)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.navigation = Navigation(self, on_navigate, version)
        self.navigation.grid(row=0, column=0, sticky="nsw")

        self.workspace = ctk.CTkFrame(self, fg_color=COLORS["app"], corner_radius=0)
        self.workspace.grid(row=0, column=1, sticky="nsew")
        self.workspace.grid_rowconfigure(1, weight=1)
        self.workspace.grid_columnconfigure(0, weight=1)

        self.header = AppHeader(self.workspace)
        self.header.grid(row=0, column=0, sticky="ew", padx=CONTENT_PADDING, pady=(24, 18))
        self.view_host = ctk.CTkFrame(self.workspace, fg_color=COLORS["app"], corner_radius=0)
        self.view_host.grid(
            row=1, column=0, sticky="nsew",
            padx=(CONTENT_PADDING, CONTENT_PADDING), pady=(0, SPACE["lg"]),
        )
        self.view_host.grid_rowconfigure(0, weight=1)
        self.view_host.grid_columnconfigure(0, weight=1)

    def set_page(self, view_id: str, title: str, subtitle: str) -> None:
        self.navigation.set_active(view_id)
        self.header.set_page(title, subtitle)
