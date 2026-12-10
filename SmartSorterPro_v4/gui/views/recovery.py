"""Current folder-local recovery journal view, separate from global operation history."""

import os
import time
import customtkinter as ctk

from gui.components.surface_card import SurfaceCard
from gui.components.responsive_grid import bind_responsive_wraplength
from core.path_utils import is_reparse_point
from gui.theme.tokens import COLORS, make_font
from gui.views.base import BaseView


def journal_is_available(path: str) -> bool:
    """A recovery journal is available only as a regular, non-reparse file."""
    return bool(path and not is_reparse_point(path) and os.path.isfile(path))


class RecoveryView(BaseView):
    def __init__(self, master, app):
        super().__init__(master, app)
        card = SurfaceCard(self)
        card.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 16))
        ctk.CTkLabel(
            card, text="ТЕКУЩИЙ ЖУРНАЛ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 6))
        self.status = ctk.CTkLabel(
            card, text="Папка не выбрана", anchor="w",
            text_color=COLORS["text"], font=make_font("section", "bold"),
        )
        self.status.pack(anchor="w", padx=18, pady=(0, 6))
        self.details = ctk.CTkLabel(
            card, text="", anchor="w", justify="left", wraplength=760,
            text_color=COLORS["text_secondary"], font=make_font("body"),
        )
        self.details.pack(fill="x", padx=18, pady=(0, 16))
        bind_responsive_wraplength(self.details, card)
        self.undo_button = ctk.CTkButton(
            card, text="Выполнить Undo", height=40,
            command=self.app.start_undo_thread,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], font=make_font("body", "bold"),
        )
        self.undo_button.pack(anchor="w", padx=18, pady=(0, 16))
        self.scope_note = ctk.CTkLabel(
            self, text="Это журнал восстановления выбранной папки. Глобальная история операций "
                       "находится в разделе «История» и не используется для Undo.",
            wraplength=760, justify="left", anchor="w",
            text_color=COLORS["warning"], font=make_font("body"),
        )
        self.scope_note.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 20))
        bind_responsive_wraplength(self.scope_note, self, horizontal_padding=48)

    def refresh(self):
        path = self.app.selected_path
        root_valid = bool(path and os.path.isdir(path) and not is_reparse_point(path))
        journal = os.path.join(path, "sort_log.json") if root_valid else ""
        exists = journal_is_available(journal)
        journal_present = bool(journal and os.path.lexists(journal))
        busy = self.app.sorting_in_progress or self.app.is_monitoring
        if exists:
            status_text = "Журнал доступен"
            status_color = COLORS["success"]
        elif journal_present:
            status_text = "Журнал недоступен или небезопасен"
            status_color = COLORS["warning"]
        else:
            status_text = (
                "Папка недоступна или небезопасна" if path and not root_valid
                else "Журнал не найден" if root_valid
                else "Папка не выбрана"
            )
            status_color = COLORS["warning"] if path and not root_valid else COLORS["text_secondary"]
        self.status.configure(text=status_text, text_color=status_color)
        if exists:
            try:
                stat = os.stat(journal)
                changed = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime))
                self.details.configure(text=f"{journal}\nРазмер: {stat.st_size:,} байт · Изменён: {changed}")
            except OSError:
                self.details.configure(text=journal)
        elif journal_present:
            self.details.configure(
                text="Файл sort_log.json существует, но не является обычным безопасным файлом. "
                     "Undo отключён, чтобы не открывать ссылку или специальный объект."
            )
        elif root_valid:
            self.details.configure(text="После сортировки журнал может быть создан в выбранной папке.")
        else:
            self.details.configure(text="Выберите существующую обычную папку без symlink/reparse point.")
        self.undo_button.configure(state="normal" if exists and not busy else "disabled")
