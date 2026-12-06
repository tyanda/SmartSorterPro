"""
Утилиты для работы с файлами: блокировка, EXIF, защита от перемещения самого себя.
"""

import datetime
import logging
import os
import sys
import time

logger = logging.getLogger("SmartSorterPro")


def get_self_filenames() -> list[str]:
    """
    Возвращает список имён файлов, которые нельзя перемещать.

    Включает: исполняемый файл, скрипт, лог сортировки.
    """
    names = ["SmartSorterPro.exe", "SmartSorterPro.py", "sort_log.json"]
    try:
        if "__file__" in globals() or "__file__" in locals():
            names.append(os.path.basename(__file__))
    except Exception:
        pass
    try:
        if sys.executable:
            names.append(os.path.basename(sys.executable))
    except Exception:
        pass
    return list(set(names))


def is_file_locked(file_path: str) -> bool:
    """
    Проверяет, занят ли файл другим процессом.

    Двухуровневая проверка:
    1. Сравнение размера файла с интервалом 100 мс (для скачивающихся файлов)
    2. Попытка открыть файл на чтение

    Args:
        file_path: Путь к файлу

    Returns:
        True если файл занят, False если свободен
    """
    # Уровень 1: проверка изменения размера
    try:
        size1 = os.path.getsize(file_path)
        time.sleep(0.1)
        size2 = os.path.getsize(file_path)
        if size1 != size2:
            return True
    except OSError:
        return True

    # Уровень 2: проверка эксклюзивного доступа
    try:
        with open(file_path, "rb"):
            pass
        return False
    except (PermissionError, OSError):
        return True


def get_photo_date(file_path: str) -> str | None:
    """
    Пытается получить оригинальную дату создания фото из EXIF метаданных.

    Поддерживает HEIC через pillow_heif (если установлен).

    Args:
        file_path: Путь к файлу изображения

    Returns:
        Строка "YYYY-MM" или None, если дату не удалось определить
    """
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS

        # Регистрируем HEIC opener, если файл .heic
        if file_path.lower().endswith(".heic"):
            try:
                import pillow_heif

                pillow_heif.register_heif_opener()
            except ImportError:
                pass

        with Image.open(file_path) as img:
            exif = img.getexif()
            if exif:
                # Проверяем основные теги
                for tag, value in exif.items():
                    decoded_tag = TAGS.get(tag, tag)
                    if decoded_tag in ("DateTime", "DateTimeOriginal"):
                        if value and isinstance(value, str) and len(value) >= 7:
                            return value[:7].replace(":", "-")

                # Проверяем Exif SubIFD (тег 0x8769)
                try:
                    exif_data = exif.get_ifd(0x8769)
                    if exif_data:
                        dt_orig = exif_data.get(36867)  # DateTimeOriginal
                        if dt_orig and isinstance(dt_orig, str) and len(dt_orig) >= 7:
                            return dt_orig[:7].replace(":", "-")
                except Exception:
                    pass
    except Exception:
        pass
    return None


def get_file_date(file_path: str) -> str:
    """
    Получает дату файла в формате "YYYY-MM".

    Приоритет: EXIF (для фото) > mtime > текущая дата.

    Args:
        file_path: Путь к файлу

    Returns:
        Строка "YYYY-MM"
    """
    # Пробуем EXIF для изображений
    photo_date = get_photo_date(file_path)
    if photo_date:
        return photo_date

    # Пробуем mtime
    try:
        mtime = os.path.getmtime(file_path)
        return datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m")
    except Exception:
        return datetime.datetime.now().strftime("%Y-%m")
