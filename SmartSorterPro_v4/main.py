"""
Smart Pro Sorter v4 — точка входа в приложение.

Запускает проверку зависимостей, затем главное окно GUI.
"""

import sys
import os

# Добавляем корень проекта в sys.path для корректного импорта модулей
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Проверка зависимостей ДО импорта customtkinter
from utils.dependency_checker import check_dependencies

check_dependencies()

# Позволяет CI проверить собранный frozen executable без открытия GUI.
if "--smoke-test" in sys.argv[1:]:
    from utils.smoke_test import run_smoke_test

    raise SystemExit(run_smoke_test())


# Теперь можно импортировать GUI
from gui.app import SmartSorterApp


def main():
    """Точка входа в приложение."""
    app = SmartSorterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
