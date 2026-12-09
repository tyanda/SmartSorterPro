"""Project Protection explanation based on the current sorter contract."""

import customtkinter as ctk

from gui.components.surface_card import SurfaceCard
from gui.components.responsive_grid import bind_responsive_wraplength
from gui.theme.tokens import COLORS, make_font
from gui.views.base import BaseView


class ProtectionView(BaseView):
    def __init__(self, master, app):
        super().__init__(master, app)
        card = SurfaceCard(self)
        card.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 16))
        self.value = ctk.CTkLabel(
            card, text="Активна", text_color=COLORS["success"],
            font=make_font("section", "bold"),
        )
        self.value.pack(anchor="w", padx=18, pady=(18, 6))
        self.detail = ctk.CTkLabel(
            card, text="", anchor="w", justify="left", wraplength=760,
            text_color=COLORS["text"], font=make_font("body"),
        )
        self.detail.pack(fill="x", padx=18, pady=(0, 18))
        bind_responsive_wraplength(self.detail, card)
        scope = SurfaceCard(self)
        scope.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 16))
        ctk.CTkLabel(
            scope, text="ОБЛАСТЬ ПРОВЕРКИ", anchor="w",
            text_color=COLORS["text_secondary"], font=make_font("caption", "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 6))
        scope_detail = ctk.CTkLabel(
            scope,
            text=(
                "Сервис проверяет выбранную папку и её родительские каталоги, а также "
                "непосредственные дочерние папки. Внутрь дочерних папок рекурсивно не заходит. "
                "Признаки проектов включают .git, файлы конфигурации разработки и известные "
                "расширения проектных файлов."
            ),
            anchor="w", justify="left", wraplength=760,
            text_color=COLORS["text"], font=make_font("body"),
        )
        scope_detail.pack(fill="x", padx=18, pady=(0, 16))
        bind_responsive_wraplength(scope_detail, scope)
        ctk.CTkLabel(
            self, text="Защита не заменяет резервную копию.",
            text_color=COLORS["warning"], font=make_font("body"),
        ).grid(row=4, column=0, sticky="w", padx=24, pady=(0, 20))

    def refresh(self):
        enabled = bool(self.app.get_config().get("protect_projects", True))
        self.value.configure(
            text="Активна" if enabled else "Отключена",
            text_color=COLORS["success"] if enabled else COLORS["warning"],
        )
        self.detail.configure(
            text=(
                "Project Protection включена в текущей конфигурации. Обнаруженные "
                "проектные каталоги пропускаются, файлы остаются на месте."
                if enabled else
                "Project Protection выключена в конфигурации. Не рекомендуется выполнять "
                "сортировку каталогов с исходниками проектов."
            )
        )
