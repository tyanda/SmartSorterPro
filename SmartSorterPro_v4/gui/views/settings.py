"""Settings: preserve the existing appearance selector and show verified config state."""

import customtkinter as ctk

from gui.components.surface_card import SurfaceCard
from gui.components.responsive_grid import bind_responsive_wraplength
from gui.theme.tokens import COLORS, make_font
from gui.views.base import BaseView


class SettingsView(BaseView):
    THEMES = ["System", "Dark", "Light"]

    def __init__(self, master, app):
        super().__init__(master, app)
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

        config = SurfaceCard(self)
        config.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 16))
        ctk.CTkLabel(
            config, text="ТЕКУЩАЯ КОНФИГУРАЦИЯ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 8))
        self.config_summary = ctk.CTkLabel(
            config, text="", anchor="w", justify="left", wraplength=760,
            text_color=COLORS["text"], font=make_font("body"),
        )
        self.config_summary.pack(fill="x", padx=18, pady=(0, 16))
        bind_responsive_wraplength(self.config_summary, config)
        self.scope_note = ctk.CTkLabel(
            self, text="Редактирование категорий и правил классификации не добавлено: "
                       "текущая версия config_loader предоставляет загрузку и валидацию, "
                       "а прежний GUI не содержал редактора этих параметров.",
            wraplength=760, justify="left", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("body"),
        )
        self.scope_note.grid(row=4, column=0, sticky="ew", padx=24, pady=(0, 20))
        bind_responsive_wraplength(self.scope_note, self, horizontal_padding=48)

    def refresh(self):
        config = self.app.get_config()
        categories = len(config.get("extensions", {}))
        ai_enabled = bool(config.get("ai_classification", {}).get("enabled", True))
        monitoring = config.get("monitoring", {})
        interval = monitoring.get("poll_interval_ms", 5000)
        mode = "Watchdog" if monitoring.get("use_watchdog", False) else "Polling"
        self.config_summary.configure(
            text=(
                f"Категорий расширений: {categories}\n"
                f"Эвристическая классификация: {'включена' if ai_enabled else 'отключена'}\n"
                f"Режим мониторинга в конфигурации: {mode}\n"
                f"Интервал Polling: {interval} мс"
            )
        )
