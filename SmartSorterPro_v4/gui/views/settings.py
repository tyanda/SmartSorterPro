"""Settings view with a guided editor for supported category rules."""

import tkinter as tk

from tkinter import messagebox

import customtkinter as ctk

from core import config_loader
from core.config_editor import (
    BUILTIN_CATEGORIES,
    ConfigEditError,
    build_category_candidate,
    delete_category,
)
from gui.components.surface_card import SurfaceCard
from gui.components.responsive_grid import bind_responsive_wraplength
from gui.theme.tokens import COLORS, make_font
from gui.views.base import BaseView


NEW_CATEGORY_LABEL = "<Новая категория>"


def parse_list_field(value):
    """Parse a comma-separated editor field into trimmed non-empty values."""
    return [part.strip() for part in value.split(",") if part.strip()]


def format_list_field(values):
    return ", ".join(values) if values else ""


class SettingsView(BaseView):
    THEMES = ["System", "Dark", "Light"]

    def __init__(self, master, app):
        super().__init__(master, app)
        self._current_category = None
        self._dirty = False
        self._loading = False

        appearance = SurfaceCard(self)
        appearance.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 16))
        ctk.CTkLabel(
            appearance, text="ВНЕШНИЙ ВИД", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 6))
        ctk.CTkLabel(
            appearance, text="Режим отображения", anchor="w",
            text_color=COLORS["text"], font=make_font("body"),
        ).pack(anchor="w", padx=18, pady=(0, 6))
        self.theme_option = ctk.CTkOptionMenu(
            appearance, values=self.THEMES, command=self.app.change_theme,
            width=180, height=36, font=make_font("body"),
            fg_color=COLORS["accent"], button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"], text_color=COLORS["on_accent"],
        )
        self.theme_option.pack(anchor="w", padx=18, pady=(0, 16))
        self.theme_option.set(self.app.current_theme)

        editor = SurfaceCard(self)
        editor.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 16))
        editor.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            editor, text="КАТЕГОРИИ И ПРАВИЛА СОРТИРОВКИ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(16, 8))

        self.config_path_label = ctk.CTkLabel(
            editor, text="", anchor="w", justify="left", wraplength=760,
            text_color=COLORS["text_secondary"], font=make_font("caption"),
        )
        self.config_path_label.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 12))
        bind_responsive_wraplength(self.config_path_label, editor)

        category_row = ctk.CTkFrame(editor, fg_color="transparent")
        category_row.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 12))
        self.category_option = ctk.CTkOptionMenu(
            category_row, values=[NEW_CATEGORY_LABEL],
            command=self._on_category_selected, width=260, height=36,
            font=make_font("body"), fg_color=COLORS["surface_alt"],
            button_color=COLORS["surface_alt"],
            button_hover_color=COLORS["border"],
            text_color=COLORS["text"],
        )
        self.category_option.pack(side="left")
        self.new_button = ctk.CTkButton(
            category_row, text="Новая", width=90, height=36,
            command=self._start_new_category,
            fg_color=COLORS["surface_alt"], hover_color=COLORS["border"],
            text_color=COLORS["text"], font=make_font("body"),
        )
        self.new_button.pack(side="left", padx=(8, 0))
        self.delete_button = ctk.CTkButton(
            category_row, text="Удалить", width=90, height=36,
            command=self._delete_category,
            fg_color=COLORS["surface_alt"], hover_color=COLORS["error"],
            text_color=COLORS["text"], font=make_font("body"),
            state="disabled",
        )
        self.delete_button.pack(side="left", padx=(8, 0))

        self.name_entry = self._add_field(editor, 3, "Название категории")
        self.extensions_entry = self._add_field(
            editor, 5, "Расширения (через запятую, например .jpg, .png)"
        )
        self.aliases_entry = self._add_field(
            editor, 7, "Папки-псевдонимы (через запятую)"
        )
        self.patterns_entry = self._add_field(
            editor, 9, "Правила по имени файла (через запятую)"
        )
        self.date_sort_var = tk.BooleanVar(master=self, value=False)
        self.date_sort_checkbox = ctk.CTkCheckBox(
            editor, text="Сортировать эту категорию по дате",
            variable=self.date_sort_var, command=self._mark_dirty,
            text_color=COLORS["text"], font=make_font("body"),
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            border_color=COLORS["border"],
        )
        self.date_sort_checkbox.grid(
            row=11, column=0, sticky="w", padx=18, pady=(8, 12)
        )

        self.validation_label = ctk.CTkLabel(
            editor, text="", anchor="w", justify="left", wraplength=760,
            text_color=COLORS["error"], font=make_font("caption"),
        )
        self.validation_label.grid(
            row=12, column=0, sticky="ew", padx=18, pady=(0, 10)
        )
        bind_responsive_wraplength(self.validation_label, editor)

        actions = ctk.CTkFrame(editor, fg_color="transparent")
        actions.grid(row=13, column=0, sticky="w", padx=18, pady=(0, 16))
        self.save_button = ctk.CTkButton(
            actions, text="Сохранить изменения", width=190, height=38,
            command=self._save_category,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], font=make_font("body", "bold"),
        )
        self.save_button.pack(side="left")
        self.cancel_button = ctk.CTkButton(
            actions, text="Отменить", width=110, height=38,
            command=self._cancel_edits,
            fg_color=COLORS["surface_alt"], hover_color=COLORS["border"],
            text_color=COLORS["text"], font=make_font("body"),
        )
        self.cancel_button.pack(side="left", padx=(8, 0))

        self.config_summary = ctk.CTkLabel(
            self, text="", anchor="w", justify="left", wraplength=760,
            text_color=COLORS["text_secondary"], font=make_font("body"),
        )
        self.config_summary.grid(
            row=4, column=0, sticky="ew", padx=24, pady=(0, 20)
        )
        bind_responsive_wraplength(self.config_summary, self, horizontal_padding=48)

        for entry in (
            self.name_entry, self.extensions_entry,
            self.aliases_entry, self.patterns_entry,
        ):
            entry.bind("<KeyRelease>", self._mark_dirty)

        self.refresh()

    @staticmethod
    def _add_field(parent, row, label_text):
        ctk.CTkLabel(
            parent, text=label_text, anchor="w",
            text_color=COLORS["text"], font=make_font("body"),
        ).grid(row=row, column=0, sticky="ew", padx=18, pady=(4, 3))
        entry = ctk.CTkEntry(
            parent, height=36, font=make_font("body"),
            fg_color=COLORS["surface_alt"], border_color=COLORS["border"],
            text_color=COLORS["text"],
        )
        entry.grid(row=row + 1, column=0, sticky="ew", padx=18, pady=(0, 6))
        return entry

    @staticmethod
    def _set_entry(entry, value):
        entry.configure(state="normal")
        entry.delete(0, "end")
        entry.insert(0, value)

    def _mark_dirty(self, _event=None):
        if not self._loading:
            self._dirty = True
            self.validation_label.configure(text="Есть несохранённые изменения.")

    def _categories(self, config):
        names = set()
        for field in ("extensions", "folder_aliases", "name_patterns"):
            values = config.get(field, {})
            if isinstance(values, dict):
                names.update(values)
        return sorted(names, key=str.casefold)

    def _refresh_category_choices(self, selected=None):
        categories = self._categories(config_loader.get_config())
        values = [NEW_CATEGORY_LABEL, *categories]
        self.category_option.configure(values=values)
        self.category_option.set(selected if selected in categories else NEW_CATEGORY_LABEL)

    def _load_new_category(self):
        self._loading = True
        self._current_category = None
        self._refresh_category_choices()
        for entry in (
            self.name_entry, self.extensions_entry,
            self.aliases_entry, self.patterns_entry,
        ):
            self._set_entry(entry, "")
        self.date_sort_var.set(False)
        self.name_entry.configure(state="normal")
        self.delete_button.configure(state="disabled")
        self._dirty = False
        self.validation_label.configure(text="Добавьте хотя бы одно расширение или правило имени файла.")
        self._loading = False

    def _load_category(self, name):
        config = config_loader.get_config()
        self._loading = True
        self._current_category = name
        self._refresh_category_choices(name)
        self._set_entry(self.name_entry, name)
        self._set_entry(
            self.extensions_entry,
            format_list_field(config.get("extensions", {}).get(name, [])),
        )
        self._set_entry(
            self.aliases_entry,
            format_list_field(config.get("folder_aliases", {}).get(name, [])),
        )
        self._set_entry(
            self.patterns_entry,
            format_list_field(config.get("name_patterns", {}).get(name, [])),
        )
        self.date_sort_var.set(name in config.get("date_sort_categories", []))
        is_builtin = name in BUILTIN_CATEGORIES
        if is_builtin:
            self.name_entry.configure(state="disabled")
        self.delete_button.configure(state="disabled" if is_builtin else "normal")
        self._dirty = False
        self.validation_label.configure(
            text=(
                "Встроенная категория: имя закреплено классификатором."
                if is_builtin else ""
            )
        )
        self._loading = False

    def _confirm_leave(self):
        if not self._dirty:
            return True
        choice = messagebox.askyesnocancel(
            "Несохранённые изменения",
            "Сохранить изменения перед переключением категории?",
            parent=self,
        )
        if choice is None:
            return False
        if choice:
            return self._save_category()
        self._dirty = False
        return True

    def _on_category_selected(self, selected):
        previous = self._current_category or NEW_CATEGORY_LABEL
        if not self._confirm_leave():
            self.category_option.set(previous)
            return
        if selected == NEW_CATEGORY_LABEL:
            self._load_new_category()
        else:
            self._load_category(selected)

    def _start_new_category(self):
        if self._confirm_leave():
            self._load_new_category()

    def _save_category(self):
        config = config_loader.get_config()
        new_name = self.name_entry.get().strip()
        try:
            candidate = build_category_candidate(
                config,
                self._current_category,
                new_name,
                extensions=parse_list_field(self.extensions_entry.get()),
                folder_aliases=parse_list_field(self.aliases_entry.get()),
                name_patterns=parse_list_field(self.patterns_entry.get()),
                date_sort=bool(self.date_sort_var.get()),
            )
        except ConfigEditError as exc:
            self.validation_label.configure(text="\n".join(exc.errors))
            return False

        if not config_loader.save_config(candidate):
            self.validation_label.configure(
                text="Не удалось сохранить конфигурацию. Исходный файл не заменён."
            )
            return False

        config_loader.reload_config()
        self._current_category = new_name
        self._dirty = False
        self._load_category(new_name)
        self._update_summary()
        self.validation_label.configure(text="Изменения сохранены.")
        if hasattr(self.app, "refresh_views"):
            self.app.refresh_views()
        return True

    def _delete_category(self):
        name = self._current_category
        if not name or name in BUILTIN_CATEGORIES:
            return
        confirmed = messagebox.askyesno(
            "Удалить категорию",
            f"Удалить категорию «{name}» и связанные расширения, псевдонимы, "
            "правила имени и настройку сортировки по дате?",
            parent=self,
        )
        if not confirmed:
            return
        try:
            candidate = delete_category(config_loader.get_config(), name)
        except ConfigEditError as exc:
            self.validation_label.configure(text="\n".join(exc.errors))
            return
        if not config_loader.save_config(candidate):
            self.validation_label.configure(
                text="Не удалось сохранить конфигурацию. Категория не удалена."
            )
            return
        config_loader.reload_config()
        self._current_category = None
        self._dirty = False
        self._load_new_category()
        self._update_summary()
        if hasattr(self.app, "refresh_views"):
            self.app.refresh_views()

    def _cancel_edits(self):
        self._dirty = False
        config_loader.reload_config()
        if self._current_category in self._categories(config_loader.get_config()):
            self._load_category(self._current_category)
        else:
            self._load_new_category()
        self._update_summary()

    def _update_summary(self):
        config = config_loader.get_config()
        self.config_path_label.configure(text=f"Активный файл: {config_loader.CONFIG_PATH}")
        self.config_summary.configure(
            text=(
                f"Категорий: {len(self._categories(config))}. "
                "Правила применяются к следующим операциям анализа и сортировки. "
                "Имена встроенных категорий закреплены; пользовательские категории "
                "можно переименовывать и удалять."
            )
        )

    def refresh(self):
        self.theme_option.set(self.app.current_theme)
        self._update_summary()
        if self._dirty:
            return
        config = config_loader.get_config()
        categories = self._categories(config)
        if self._current_category in categories:
            self._load_category(self._current_category)
        elif categories:
            self._load_category(categories[0])
        else:
            self._load_new_category()
