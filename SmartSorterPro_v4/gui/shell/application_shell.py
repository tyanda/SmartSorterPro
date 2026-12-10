"""Persistent application shell with navigation and global operation progress."""

import customtkinter as ctk

from gui.components.responsive_grid import bind_responsive_wraplength
from gui.shell.header import AppHeader
from gui.shell.navigation import Navigation
from gui.theme.tokens import COLORS, CONTENT_PADDING, RADIUS, SPACE, make_font


class ApplicationShell(ctk.CTkFrame):
    def __init__(self, master, on_navigate, version: str, on_cancel=None):
        super().__init__(master, fg_color=COLORS["app"], corner_radius=0)
        self._operation_id = None
        self._progress_mode = "determinate"

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.navigation = Navigation(self, on_navigate, version)
        self.navigation.grid(row=0, column=0, rowspan=3, sticky="nsw")

        self.workspace = ctk.CTkFrame(self, fg_color=COLORS["app"], corner_radius=0)
        self.workspace.grid(row=0, column=1, sticky="nsew")
        self.workspace.grid_rowconfigure(2, weight=1)
        self.workspace.grid_columnconfigure(0, weight=1)

        self.header = AppHeader(self.workspace)
        self.header.grid(
            row=0, column=0, sticky="ew",
            padx=CONTENT_PADDING, pady=(24, 12),
        )

        self.operation_strip = ctk.CTkFrame(
            self.workspace,
            fg_color=COLORS["surface"],
            border_color=COLORS["border"],
            border_width=1,
            corner_radius=RADIUS["card"],
        )
        self.operation_strip.grid(
            row=1, column=0, sticky="ew",
            padx=CONTENT_PADDING, pady=(0, SPACE["md"]),
        )
        self.operation_strip.grid_columnconfigure(0, weight=1)
        self.operation_label = ctk.CTkLabel(
            self.operation_strip,
            text="Операция не выполняется",
            anchor="w",
            justify="left",
            wraplength=640,
            text_color=COLORS["text_secondary"],
            font=make_font("caption"),
        )
        self.operation_label.grid(
            row=0, column=0, sticky="ew", padx=(14, 8), pady=(8, 2)
        )
        bind_responsive_wraplength(
            self.operation_label, self.operation_strip, horizontal_padding=132
        )
        self.cancel_button = ctk.CTkButton(
            self.operation_strip,
            text="Отменить",
            width=92,
            height=30,
            state="disabled",
            command=on_cancel,
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            border_color=COLORS["border"],
            border_width=1,
            font=make_font("caption"),
        )
        self.cancel_button.grid(
            row=0, column=1, rowspan=2, sticky="e",
            padx=(8, 12), pady=8,
        )
        self.progress_bar = ctk.CTkProgressBar(
            self.operation_strip,
            height=6,
            progress_color=COLORS["accent"],
            fg_color=COLORS["track"],
            corner_radius=RADIUS["control"],
        )
        self.progress_bar.grid(
            row=1, column=0, sticky="ew", padx=(14, 8), pady=(2, 9)
        )
        self.progress_bar.set(0.0)

        self.view_host = ctk.CTkFrame(self.workspace, fg_color=COLORS["app"], corner_radius=0)
        self.view_host.grid(
            row=2, column=0, sticky="nsew",
            padx=(CONTENT_PADDING, CONTENT_PADDING), pady=(0, SPACE["lg"]),
        )
        self.view_host.grid_rowconfigure(0, weight=1)
        self.view_host.grid_columnconfigure(0, weight=1)

    def set_page(self, view_id: str, title: str, subtitle: str) -> None:
        self.navigation.set_active(view_id)
        self.header.set_page(title, subtitle)

    def set_operation_state(
        self,
        operation_id: str | None,
        state: str,
        message: str,
        *,
        cancellable: bool = False,
        progress: float | None = None,
    ) -> None:
        """Set the persistent operation strip from the UI coordinator."""
        self._operation_id = operation_id
        self.operation_label.configure(text=message)
        self.cancel_button.configure(state="normal" if cancellable else "disabled")
        if progress is None:
            if state == "UndoRunning":
                self._set_indeterminate(True)
            elif state in {"Scanning", "Sorting"}:
                self._set_indeterminate(False)
                self.progress_bar.set(0.0)
            return
        self._set_indeterminate(False)
        self.progress_bar.set(max(0.0, min(1.0, float(progress))))

    def set_operation_progress(self, progress_event) -> bool:
        """Apply a coalesced worker event only while its operation is current."""
        if progress_event.operation_id != self._operation_id:
            return False
        self.operation_label.configure(text=progress_event.message)
        self.cancel_button.configure(
            state="normal" if progress_event.cancellable else "disabled"
        )
        if progress_event.progress is None:
            self._set_indeterminate(True)
        else:
            self._set_indeterminate(False)
            self.progress_bar.set(progress_event.progress)
        return True

    def _set_indeterminate(self, enabled: bool) -> None:
        mode = "indeterminate" if enabled else "determinate"
        if mode == self._progress_mode:
            return
        self.progress_bar.stop()
        self.progress_bar.configure(mode=mode)
        self._progress_mode = mode
        if enabled:
            self.progress_bar.start()
