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

from .path_utils import UnsafePathError, validate_path_component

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
        "Audio_Pro": [".wav", ".flac", ".mp3", ".m4a", ".ogg", ".cue", ".mid", ".midi", ".sf2"],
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



def _validate_config(config: dict) -> dict:
    """Sanitize known configuration fields while preserving forward-compatible keys."""
    if not isinstance(config, dict):
        logger.warning("Корень конфигурации должен быть объектом; используются значения по умолчанию")
        config = {}

    validated = deepcopy(config)

    def valid_string(value) -> bool:
        return isinstance(value, str) and bool(value.strip())

    # These maps are consumed as dictionaries of string lists by the sorter
    # and classifier. Invalid categories or list values must never reach them.
    for field in ("extensions", "folder_aliases", "name_patterns"):
        default_map = DEFAULT_CONFIG[field]
        raw_map = validated.get(field, default_map)
        if not isinstance(raw_map, dict):
            logger.warning("config.%s должен быть объектом; используются значения по умолчанию", field)
            validated[field] = deepcopy(default_map)
            continue

        clean_map = {}
        for category, values in raw_map.items():
            if not valid_string(category):
                logger.warning("В config.%s пропущена категория с некорректным именем", field)
                continue
            try:
                validate_path_component(category)
            except UnsafePathError:
                logger.warning("В config.%s пропущена небезопасная категория: %r", field, category)
                continue
            if not isinstance(values, list):
                logger.warning("config.%s.%s должен быть списком; используется значение по умолчанию", field, category)
                clean_map[category] = deepcopy(default_map.get(category, []))
                continue

            clean_values = []
            invalid_items = False
            for value in values:
                if not valid_string(value):
                    invalid_items = True
                    continue
                normalized = value.strip()
                if field == "folder_aliases":
                    try:
                        validate_path_component(normalized)
                    except UnsafePathError:
                        invalid_items = True
                        continue
                if field == "extensions":
                    normalized = normalized.lower()
                    if not normalized.startswith("."):
                        invalid_items = True
                        continue
                clean_values.append(normalized)

            if invalid_items:
                logger.warning("В config.%s.%s найдены некорректные элементы", field, category)
                clean_map[category] = deepcopy(default_map.get(category, clean_values))
            else:
                clean_map[category] = list(dict.fromkeys(clean_values))
        validated[field] = clean_map

    date_categories = validated.get("date_sort_categories", DEFAULT_CONFIG["date_sort_categories"])
    if not isinstance(date_categories, list) or any(not valid_string(item) for item in date_categories):
        logger.warning("config.date_sort_categories должен быть списком строк; используются значения по умолчанию")
        validated["date_sort_categories"] = deepcopy(DEFAULT_CONFIG["date_sort_categories"])
    else:
        safe_date_categories = []
        for item in date_categories:
            try:
                safe_date_categories.append(validate_path_component(item.strip()))
            except UnsafePathError:
                logger.warning("Пропущена небезопасная категория даты: %r", item)
        validated["date_sort_categories"] = list(dict.fromkeys(safe_date_categories))

    for section, bool_fields in {
        "ai_classification": (
            "enabled",
            "use_content_signatures",
            "use_semantic_patterns",
            "use_date_patterns",
        ),
        "monitoring": ("use_watchdog",),
    }.items():
        defaults = DEFAULT_CONFIG[section]
        values = validated.get(section, defaults)
        if not isinstance(values, dict):
            logger.warning("config.%s должен быть объектом; используются значения по умолчанию", section)
            values = deepcopy(defaults)
        else:
            values = deepcopy(values)
            for field in bool_fields:
                if type(values.get(field, defaults[field])) is not bool:
                    logger.warning("config.%s.%s должен быть boolean; используется значение по умолчанию", section, field)
                    values[field] = defaults[field]
        validated[section] = values

    monitoring = validated["monitoring"]
    interval = monitoring.get("poll_interval_ms", DEFAULT_CONFIG["monitoring"]["poll_interval_ms"])
    if type(interval) is not int or not 250 <= interval <= 600000:
        logger.warning("config.monitoring.poll_interval_ms должен быть целым числом от 250 до 600000")
        monitoring["poll_interval_ms"] = DEFAULT_CONFIG["monitoring"]["poll_interval_ms"]

    dedup_defaults = DEFAULT_CONFIG["dedup"]
    dedup = validated.get("dedup", dedup_defaults)
    if not isinstance(dedup, dict):
        logger.warning("config.dedup должен быть объектом; используются значения по умолчанию")
        dedup = deepcopy(dedup_defaults)
    else:
        dedup = deepcopy(dedup)
        sample_size = dedup.get("sample_size_mb", dedup_defaults["sample_size_mb"])
        if type(sample_size) is not int or not 1 <= sample_size <= 64:
            logger.warning("config.dedup.sample_size_mb должен быть целым числом от 1 до 64")
            dedup["sample_size_mb"] = dedup_defaults["sample_size_mb"]
        algorithm = dedup.get("hash_algorithm", dedup_defaults["hash_algorithm"])
        if algorithm != "blake2b":
            logger.warning("Поддерживается только BLAKE2b; используется значение по умолчанию")
            dedup["hash_algorithm"] = dedup_defaults["hash_algorithm"]
    validated["dedup"] = dedup

    if type(validated.get("protect_projects", DEFAULT_CONFIG.get("protect_projects", True))) is not bool:
        logger.warning("config.protect_projects должен быть boolean; используется значение по умолчанию")
        validated["protect_projects"] = DEFAULT_CONFIG.get("protect_projects", True)

    return validated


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
        merged = _validate_config(_deep_merge(DEFAULT_CONFIG, config))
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
        config = _validate_config(_deep_merge(DEFAULT_CONFIG, config))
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
    path = load_user_settings().get("last_directory", "")
    return path.strip() if isinstance(path, str) else ""


def save_last_directory(path: str) -> None:
    """Сохраняет последний использованный путь."""
    if not isinstance(path, str) or not path.strip():
        logger.warning("Последний путь должен быть непустой строкой")
        return
    settings = load_user_settings()
    settings["last_directory"] = path
    save_user_settings(settings)
