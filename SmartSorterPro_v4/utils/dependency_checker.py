"""
Проверка зависимостей при запуске приложения.

Автономный модуль, который работает ДО импорта customtkinter.
Если customtkinter не установлен — использует стандартный tkinter для отображения окна.
"""

import importlib.util
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox

# Список проверяемых зависимостей: (pip_имя, import_имя, обязательная)
DEPENDENCIES = [
    ("customtkinter", "customtkinter", True),
    ("Pillow", "PIL", True),
    ("pillow-heif", "pillow_heif", False),
]


def _check_missing() -> list[tuple[str, str, bool]]:
    """Возвращает список отсутствующих зависимостей."""
    missing = []
    for pip_name, import_name, required in DEPENDENCIES:
        if importlib.util.find_spec(import_name) is None:
            missing.append((pip_name, import_name, required))
    return missing


def _show_tkinter_dialog(missing: list[tuple[str, str, bool]]) -> bool:
    """
    Показывает диалог через стандартный tkinter, если customtkinter не доступен.
    Возвращает True, если пользователь согласился установить зависимости.
    """
    msg = "Не найдены обязательные пакеты:\n\n"
    for name, _, req in missing:
        if req:
            msg += f"• {name}\n"
    msg += "\nУстановить все отсутствующие пакеты автоматически?"

    root = tk.Tk()
    root.withdraw()
    result = messagebox.askyesno("Зависимости", msg)
    root.destroy()
    return result


def _install_missing(missing: list[tuple[str, str, bool]]) -> None:
    """Устанавливает отсутствующие пакеты через pip."""
    for pip_name, _, _ in missing:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", pip_name],
            check=True,
        )


def _show_ctk_dialog(missing: list[tuple[str, str, bool]]) -> None:
    """
    Показывает красивое окно проверки зависимостей через customtkinter.
    Вызывается ТОЛЬКО если customtkinter уже импортирован.
    """
    import customtkinter as ctk

    ctk.set_appearance_mode("System")
    win = ctk.CTk()
    win.title("Проверка зависимостей")
    win.geometry("420x340")
    win.resizable(False, False)

    ctk.CTkLabel(
        win,
        text="SmartSorterPro v4",
        font=ctk.CTkFont(size=18, weight="bold"),
    ).pack(pady=(20, 10))

    ctk.CTkLabel(
        win,
        text="Проверка библиотек...",
        text_color="gray",
    ).pack()

    frame = ctk.CTkFrame(win)
    frame.pack(pady=15, padx=20, fill="x")

    for pip_name, import_name, required in DEPENDENCIES:
        row = ctk.CTkFrame(frame, fg_color="transparent")
        row.pack(fill="x", pady=4, padx=10)
        found = importlib.util.find_spec(import_name) is not None
        icon = "✓" if found else "✗"
        color = "#2ecc71" if found else ("#e74c3c" if required else "#f39c12")
        ctk.CTkLabel(
            row,
            text=icon,
            text_color=color,
            font=ctk.CTkFont(size=16, weight="bold"),
            width=20,
        ).pack(side="left")
        label_text = pip_name + (" (для HEIC)" if "heif" in pip_name else "")
        ctk.CTkLabel(row, text=label_text, anchor="w").pack(side="left", padx=8)
        if not found:
            status = "требуется" if required else "опционально"
            ctk.CTkLabel(row, text=status, text_color=color).pack(side="right")

    def install_and_exit():
        btn.configure(state="disabled", text="Установка...")
        win.update()
        try:
            _install_missing(missing)
        except subprocess.CalledProcessError as exc:
            messagebox.showerror(
                "Ошибка установки",
                f"Не удалось установить зависимости (код {exc.returncode}). Проверьте интернет и права доступа.",
            )
            btn.configure(state="normal", text="Повторить установку")
            return
        messagebox.showinfo(
            "Готово",
            "Команды установки завершились успешно. Перезапустите приложение.",
        )
        win.destroy()
        sys.exit(0)

    if missing:
        btn = ctk.CTkButton(
            win,
            text="Установить отсутствующие",
            fg_color="#2ecc71",
            command=install_and_exit,
        )
        btn.pack(pady=10)

        has_required_missing = any(
            importlib.util.find_spec(imp) is None and req
            for _, imp, req in DEPENDENCIES
        )
        if not has_required_missing:
            ctk.CTkButton(
                win,
                text="Продолжить (без HEIC)",
                fg_color="transparent",
                border_width=1,
                command=win.destroy,
            ).pack()
    else:
        ctk.CTkButton(win, text="Продолжить", command=win.destroy).pack(pady=20)

    win.mainloop()


def check_dependencies() -> bool:
    """
    Проверяет наличие всех зависимостей.

    Если customtkinter не установлен — использует стандартный tkinter.
    Если отсутствуют обязательные зависимости — предлагает установить.

    Returns:
        True если можно продолжать работу, False если нужно выйти.
    """
    missing = _check_missing()
    if not missing:
        return True

    # Пробуем импортировать customtkinter для красивого окна
    try:
        import customtkinter as ctk  # noqa: F401

        _show_ctk_dialog(missing)
    except ImportError:
        # Если customtkinter недоступен — используем стандартный tkinter
        if _show_tkinter_dialog(missing):
            try:
                _install_missing(missing)
            except subprocess.CalledProcessError as exc:
                messagebox.showerror(
                    "Ошибка установки",
                    f"Не удалось установить зависимости (код {exc.returncode}).",
                )
                sys.exit(1)
            messagebox.showinfo(
                "Готово",
                "Команды установки завершились успешно. Перезапустите приложение.",
            )
        else:
            messagebox.showwarning(
                "Внимание",
                "Работа приложения без обязательных библиотек невозможна.",
            )
        sys.exit(0)

    return True
