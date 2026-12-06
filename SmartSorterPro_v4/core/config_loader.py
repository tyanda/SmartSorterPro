"""
Загрузчик конфигурации из config.json + пользовательских настроек.

Позволяет пользователю настраивать категории, расширения и синонимы
без изменения кода программы. Сохраняет последний выбранный путь.
"""

import json
import logging
import os
import sys
import tempfile
from copy import deepcopy
from pathlib import Path

logger = logging.getLogger("SmartSorterPro")

# В установленной сборке настройки хранятся в профиле пользователя.
APP_DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "SmartSorterPro"
if getattr(sys, "frozen", False):
    CONFIG_PATH = str(APP_DATA_DIR / "config.json")
else:
    CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")
USER_CONFIG_PATH = APP_DATA_DIR / "user_settings.json"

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


def _deep_merge(base: dict, override: dict) -> dict:
    """Рекурсивно объединяет конфигурацию с сохранением вложенных дефолтов."""
    merged = deepcopy(base)
    for key, value in override.items():
        if key not in merged:
            merged[key] = value
        elif isinstance(merged[key], dict):
            if isinstance(value, dict):
                merged[key] = _deep_merge(merged[key], value)
            else:
                logger.warning("Некорректный тип config.%s; используются значения по умолчанию", key)
        elif type(value) is type(merged[key]):
            merged[key] = value
        else:
            logger.warning("Некорректный тип config.%s; используются значения по умолчанию", key)
    return merged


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

    config_source = Path(CONFIG_PATH)
    if not config_source.exists() and getattr(sys, "frozen", False):
        bundled_config = Path(getattr(sys, "_MEIPASS", "")) / "config.json"
        if bundled_config.is_file():
            config_source = bundled_config
    if not config_source.exists():
        logger.warning("config.json не найден, используются настройки по умолчанию")
        _config_cache = deepcopy(DEFAULT_CONFIG)
        return _config_cache

    try:
        with open(config_source, "r", encoding="utf-8") as f:
            config = json.load(f)

        # Мержим с дефолтной конфигурацией (чтобы новые поля появлялись)
        if not isinstance(config, dict):
            raise ValueError("Корень config.json должен быть JSON-объектом")
        merged = _deep_merge(DEFAULT_CONFIG, config)
        _config_cache = merged
        logger.info("Конфигурация загружена из config.json")
        return _config_cache
    except (json.JSONDecodeError, OSError, ValueError, TypeError) as e:
        logger.error("Ошибка загрузки config.json: %s. Используются настройки по умолчанию.", e)
        _config_cache = deepcopy(DEFAULT_CONFIG)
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
        if not isinstance(config, dict):
            raise TypeError("Конфигурация должна быть словарём")
        target = Path(CONFIG_PATH)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(prefix=".config.", suffix=".tmp", dir=str(target.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_path, target)
        except Exception:
            try:
                os.unlink(temp_path)
            except OSError:
                pass
            raise
        global _config_cache
        _config_cache = deepcopy(config)
        logger.info("Конфигурация сохранена: %s", target)
        return True
    except (OSError, TypeError, ValueError) as e:
        logger.error("Ошибка сохранения config.json: %s", e)
        return False


# ─── Пользовательские настройки (последний путь, etc.) ─────────────────────


def load_user_settings() -> dict:
    """Загружает пользовательские настройки; повреждённый файл не ломает запуск."""
    try:
        if USER_CONFIG_PATH.exists():
            data = json.loads(USER_CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
            logger.warning("user_settings.json должен содержать JSON-объект")
    except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
        logger.warning("Не удалось загрузить пользовательские настройки: %s", exc)
    return {}


def save_user_settings(data: dict) -> bool:
    """Атомарно сохраняет пользовательские настройки через временный файл."""
    temp_path = None
    try:
        if not isinstance(data, dict):
            raise TypeError("Пользовательские настройки должны быть словарём")
        USER_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(
            prefix=".user_settings.", suffix=".tmp", dir=str(USER_CONFIG_PATH.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_path, USER_CONFIG_PATH)
            temp_path = None
            return True
        finally:
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)
    except (OSError, TypeError, ValueError) as exc:
        logger.error("Ошибка сохранения пользовательских настроек: %s", exc)
        return False


def get_last_directory() -> str:
    """Возвращает последний использованный путь из пользовательских настроек."""
    return load_user_settings().get("last_directory", "")


def save_last_directory(path: str) -> None:
    """Сохраняет последний использованный путь."""
    settings = load_user_settings()
    settings["last_directory"] = path
    save_user_settings(settings)
