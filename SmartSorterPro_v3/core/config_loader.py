"""
Загрузчик конфигурации из config.json.

Позволяет пользователю настраивать категории, расширения и синонимы
без изменения кода программы.
"""

import os
import json
import logging

logger = logging.getLogger("SmartSorterPro")

# Путь к файлу конфигурации (рядом с main.py или в корне проекта)
CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")

# Конфигурация по умолчанию (если config.json не найден)
DEFAULT_CONFIG = {
    "extensions": {
        "AI_Models": [".safetensors", ".bin", ".ckpt", ".pt"],
        "Torrents": [".torrent"],
        "Network_Configs": [".conf", ".ovpn", ".ini"],
        "Adobe_Projects": [".prproj", ".aep", ".psd", ".psb", ".ai", ".sesx", ".epr"],
        "Vector_Graphic": [".eps", ".svg", ".cdr", ".indd", ".idml", ".pdf"],
        "Design_Fonts": [".ttf", ".otf", ".woff", ".woff2", ".eot"],
        "3D_Models": [".obj", ".fbx", ".max", ".c4d", ".blend", ".stl", ".3ds", ".exr", ".hdr"],
        "Photos_RAW": [".raw", ".cr2", ".cr3", ".nef", ".arw", ".dng", ".tiff", ".tif", ".heic"],
        "Images_Web": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".ico"],
        "Video_Source": [".mp4", ".mov", ".mkv", ".avi", ".m4v", ".flv", ".webm", ".prores", ".mxf", ".srt", ".vtt"],
        "Audio_Pro": [".wav", ".flac", ".mp3", ".m4a", ".ogg", ".cue", ".flp", ".mid", ".midi", ".sf2"],
        "Docs": [".txt", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".rtf", ".json", ".xml"],
        "Archives": [".zip", ".rar", ".7z", ".tar", ".gz", ".iso", ".img"],
        "Apps": [".exe", ".msi", ".cmd", ".vbs", ".bat"]
    },
    "folder_aliases": {
        "Audio_Pro": ["Аудио", "Музыка", "Music", "Samples"],
        "Adobe_Projects": ["Проекты", "Adobe", "Projects"],
        "AI_Models": ["Модели", "Models", "LoRA"],
        "Photos_RAW": ["Фото", "RAW", "Photos"],
        "Images_Web": ["Изображения", "Картинки", "Images"],
        "Video_Source": ["Видео", "Video", "Исходники"],
        "Vector_Graphic": ["Вектор", "Vector"],
        "Design_Fonts": ["Шрифты", "Fonts"],
        "Torrents": ["Торренты"],
        "Docs": ["Документы"],
        "Archives": ["Архивы"],
        "Apps": ["Программы"]
    },
    "date_sort_categories": ["Audio_Pro", "Video_Source", "Photos_RAW", "Images_Web"],
    "name_patterns": {
        "Images_Web": ["screenshot", "скриншот", "snip"],
        "Docs": ["report", "отчет", "invoice", "счет", "договор"]
    },
    "monitoring": {
        "use_watchdog": False,
        "poll_interval_ms": 5000
    },
    "dedup": {
        "sample_size_mb": 1,
        "hash_algorithm": "sha256"
    }
}


_config_cache = None


def get_config() -> dict:
    """
    Загружает конфигурацию из config.json.

    Результат кешируется для производительности.
    Если файл не найден или повреждён — возвращается конфигурация по умолчанию.

    Returns:
        dict: Конфигурация приложения
    """
    global _config_cache

    if _config_cache is not None:
        return _config_cache

    if not os.path.exists(CONFIG_PATH):
        logger.warning("config.json не найден, используются настройки по умолчанию")
        _config_cache = DEFAULT_CONFIG
        return _config_cache

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)

        # Мержим с дефолтной конфигурацией (чтобы новые поля появлялись)
        merged = DEFAULT_CONFIG.copy()
        merged.update(config)
        _config_cache = merged
        logger.info("Конфигурация загружена из config.json")
        return _config_cache
    except (json.JSONDecodeError, OSError) as e:
        logger.error("Ошибка загрузки config.json: %s. Используются настройки по умолчанию.", e)
        _config_cache = DEFAULT_CONFIG
        return _config_cache


def reload_config() -> dict:
    """
    Принудительная перезагрузка конфигурации (сбрасывает кеш).

    Returns:
        dict: Обновлённая конфигурация
    """
    global _config_cache
    _config_cache = None
    return get_config()


def save_config(config: dict) -> bool:
    """
    Сохраняет конфигурацию в config.json.

    Args:
        config: Словарь с конфигурацией

    Returns:
        True если сохранение успешно, False в противном случае
    """
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        global _config_cache
        _config_cache = config
        logger.info("Конфигурация сохранена в config.json")
        return True
    except (OSError, TypeError) as e:
        logger.error("Ошибка сохранения config.json: %s", e)
        return False
