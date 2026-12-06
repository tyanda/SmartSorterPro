"""
Smart Pro Sorter v3 — точка входа в приложение.

Запускает главное окно GUI.
"""

import sys
import os

# Добавляем корень проекта в sys.path для корректного импорта модулей
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui.app import SmartSorterApp


def main():
    """Точка входа в приложение."""
    app = SmartSorterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
