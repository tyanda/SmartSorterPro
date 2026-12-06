"""
Загрузчик конфигурации из config.json + пользовательских настроек.

Позволяет пользователю настраивать категории, расширения и синонимы
без изменения кода программы. Сохраняет последний выбранный путь.
"""

import json
import logging
import os
from pathlib import Path

logger = logging.getLogger("SmartSorterPro")

# Путь к файлу конфигурации (рядом с main.py или в корне проекта)
CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")

# Путь к пользовательскому конфигу (сохраняется последний путь и настройки)
USER_CONFIG_PATH = Path.home() / ".smartsorter_config.json"

# Конфигурация по умолчанию
DEFAULT_CONFIG = {
    "extensions": {
        "AI_Models": [".safetensors", ".bin", ".ckpt", ".pt"],
        "Torrents": [".torrent"],
        "Network_Configs": [".conf", ".ovpn", ".ini"],
        "Adobe_Projects": [".prproj", ".aep", ".psd", ".psb", ".ai", ".sesx", ".epr"],
        "Vector_Graphic": [".eps", ".svg", ".cdr", ".indd", ".idml"],
        "Design_Fonts": [".ttf", ".otf", ".woff", ".woff2", ".eot"],
        "3D_Models": [".obj", ".fbx", ".max", ".c4d", ".blend", ".stl", ".3ds", ".exr", ".hdr"],
        "Photos_RAW": [".raw", ".cr2", ".cr3", ".nef", ".arw", ".dng", ".tiff", ".tif", ".heic"],
        "Images_Web": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".ico"],
        "Video_Source": [".mp4", ".mov", ".mkv", ".avi", ".m4v", ".flv", ".webm", ".prores", ".mxf", ".srt", ".vtt"],
        "Audio_Pro": [".wav", ".flac", ".mp3", ".m4a", ".ogg", ".cue", ".flp", ".mid", ".midi", ".sf2"],
        "Docs": [".txt", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".rtf", ".json", ".xml"],
        "Archives": [".zip", ".rar", ".7z", ".tar", ".gz", ".iso", ".img"],
        "Apps": [".exe", ".msi", ".cmd", ".vbs", ".bat"],
        "CAD": [".dwg", ".dxf", ".step", ".stp", ".iges", ".igs"],
        "Music_Projects": [".flp", ".als", ".logicx", ".cpr", ".sesx", ".band"],
        "EBooks": [".epub", ".mobi", ".fb2", ".djvu"],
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
        "Apps": ["Программы"],
        "CAD": ["Чертежи", "CAD", "DWG"],
        "Music_Projects": ["Музыкальные проекты", "DAW", "FL Studio"],
        "EBooks": ["Книги", "Books", "Электронные книги", "ePub"],
    },
    "date_sort_categories": ["Audio_Pro", "Video_Source", "Photos_RAW", "Images_Web"],
    "name_patterns": {
        "Images_Web": ["screenshot", "скриншот", "snip", "printscreen"],
        "Docs": ["report", "отчет", "invoice", "счет", "договор", "contract", "акт"],
        "EBooks": ["book", "книга", "ebook", "epub", "mobi", "fb2", "novel", "роман"],
    },
    "ai_classification": {
        "enabled": True,
        "use_content_signatures": True,
        "use_semantic_patterns": True,
        "use_date_patterns": True,
    },
    "monitoring": {
        "use_watchdog": False,
        "poll_interval_ms": 5000,
    },
    "dedup": {
        "sample_size_mb": 1,
        "hash_algorithm": "blake2b",
    },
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
        _config_cache = DEFAULT_CONFIG.copy()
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
        _config_cache = DEFAULT_CONFIG.copy()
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


# ─── Пользовательские настройки (последний путь, etc.) ─────────────────────


def load_user_settings() -> dict:
    """
    Загружает пользовательские настройки из ~/.smartsorter_config.json.

    Returns:
        dict с настройками или пустой словарь
    """
    try:
        if USER_CONFIG_PATH.exists():
            return json.loads(USER_CONFIG_PATH.read_text("utf-8"))
    except Exception:
        pass
    return {}


def save_user_settings(data: dict) -> bool:
    """
    Сохраняет пользовательские настройки в ~/.smartsorter_config.json.

    Args:
        data: Словарь с настройками

    Returns:
        True если сохранение успешно
    """
    try:
        USER_CONFIG_PATH.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return True
    except Exception:
        return False


def get_last_directory() -> str:
    """Возвращает последний использованный путь из пользовательских настроек."""
    return load_user_settings().get("last_directory", "")


def save_last_directory(path: str) -> None:
    """Сохраняет последний использованный путь."""
    settings = load_user_settings()
    settings["last_directory"] = path
    save_user_settings(settings)
