"""
ИИ-классификация файлов по содержимому и имени.

Многоуровневая система, работающая даже если расширение ничего не говорит:

Уровень 1 — Семантические паттерны в имени файла:
  "Договор_аренды.pdf" → Docs/Договоры
  "Invoice_Microsoft.pdf" → Docs/Счета
  "IMG_2025_06_15.jpg" → Photos/2025-06

Уровень 2 — Анализ содержимого (первые байты):
  PDF с определёнными маркерами → Docs/Договоры
  ZIP с проектной структурой → Archives/Projects

Уровень 3 — Расширенный name_patterns из config.json:
  Поддержка регулярных выражений и масок

В будущем — интеграция с локальными LLM (Ollama, llama.cpp) и OCR.
"""

import os
import re
import logging
from typing import Optional

logger = logging.getLogger("SmartSorterPro")


# ─── Уровень 1: Семантические паттерны в имени файла ─────────────────────────

# Паттерны для определения подкатегорий документов
SEMANTIC_PATTERNS: dict[str, list[dict]] = {
    "Docs": [
        # Договоры и контракты
        {
            "patterns": [
                r"договор", r"contract", r"соглашение", r"agreement",
                r"контракт", r"доп\.?\s*соглашение", r"additional\s*agreement",
            ],
            "subfolder": "Договоры",
            "priority": 90,
        },
        # Счета и инвойсы
        {
            "patterns": [
                r"invoice", r"счет", r"bill", r"payment", r"оплата",
                r"счет-фактура", r"invoice_\d+",
            ],
            "subfolder": "Счета",
            "priority": 85,
        },
        # Акты и накладные
        {
            "patterns": [
                r"акт", r"act", r"накладная", r"waybill", r"приемка",
                r"acceptance", r"certificate",
            ],
            "subfolder": "Акты",
            "priority": 80,
        },
        # Отчёты
        {
            "patterns": [
                r"report", r"отчет", r"отчёт", r"summary", r"резюме",
                r"analytics", r"аналитика", r"dashboard",
            ],
            "subfolder": "Отчеты",
            "priority": 75,
        },
        # Резюме и CV
        {
            "patterns": [
                r"cv[_\s]?\d", r"resume", r"резюме", r"bio",
                r"cover\s*letter", r"сопроводительное",
            ],
            "subfolder": "Резюме",
            "priority": 70,
        },
        # Презентации
        {
            "patterns": [
                r"presentation", r"презентация", r"pitch", r"demo",
                r"slide", r"слайд", r"deck",
            ],
            "subfolder": "Презентации",
            "priority": 65,
        },
        # Бухгалтерия
        {
            "patterns": [
                r"бухгалтерия", r"accounting", r"налог", r"tax",
                r"declaration", r"декларация", r"balance", r"баланс",
            ],
            "subfolder": "Бухгалтерия",
            "priority": 60,
        },
    ],
    "Photos_RAW": [
        {
            "patterns": [
                r"img[_\-]?\d{4}", r"dsc[_\-]?\d{4}", r"dscn",
                r"p\d{7}", r"100eos", r"mgp\d+",
            ],
            "subfolder": None,  # Сортировка по дате из EXIF
            "priority": 50,
        },
    ],
    "Images_Web": [
        {
            "patterns": [
                r"screenshot", r"скриншот", r"snip", r"printscreen",
                r"screen\s*shot", r"screen\s*capture", r"scr\d+",
            ],
            "subfolder": "Скриншоты",
            "priority": 50,
        },
        {
            "patterns": [
                r"meme", r"мем", r"gif", r"tumblr", r"pinterest",
                r"instagram", r"insta",
            ],
            "subfolder": "Мемы_Соцсети",
            "priority": 40,
        },
    ],
    "Video_Source": [
        {
            "patterns": [
                r"clip", r"клип", r"render", r"rend", r"export",
                r"final[_\-]?\d", r"v\d{2,3}", r"episode", r"ep\d+",
                r"season", r"s\d{2}e\d{2}",
            ],
            "subfolder": "Проекты",
            "priority": 50,
        },
        {
            "patterns": [
                r"tutorial", r"урок", r"course", r"курс", r"lecture",
                r"лекция", r"webinar", r"вебинар",
            ],
            "subfolder": "Обучающие",
            "priority": 45,
        },
    ],
    "Audio_Pro": [
        {
            "patterns": [
                r"track", r"трек", r"master", r"мастер", r"mix",
                r"микс", r"stem", r"стейм", r"beat", r"бит",
                r"sample", r"сэмпл", r"loop", r"луп",
            ],
            "subfolder": "Проекты",
            "priority": 50,
        },
        {
            "patterns": [
                r"podcast", r"подкаст", r"episode", r"выпуск",
                r"interview", r"интервью",
            ],
            "subfolder": "Подкасты",
            "priority": 45,
        },
    ],
    "Archives": [
        {
            "patterns": [
                r"backup", r"бэкап", r"back[_\-]?\d{4}", r"dump",
                r"snapshot", r"снэпшот",
            ],
            "subfolder": "Бэкапы",
            "priority": 50,
        },
        {
            "patterns": [
                r"project", r"проект", r"archive", r"архив",
                r"old[_\-]?\d", r"legacy",
            ],
            "subfolder": "Проекты",
            "priority": 45,
        },
    ],
    "EBooks": [
        {
            "patterns": [
                r"book", r"книга", r"ebook", r"epub", r"novel",
                r"роман", r"рассказ", r"story", r"fiction",
            ],
            "subfolder": "Художественная",
            "priority": 50,
        },
        {
            "patterns": [
                r"manual", r"руководство", r"guide", r"гайд",
                r"tutorial", r"учебник", r"textbook", r"reference",
                r"справочник",
            ],
            "subfolder": "Учебная",
            "priority": 45,
        },
        {
            "patterns": [
                r"comic", r"комикс", r"manga", r"манга",
                r"graphic\s*novel",
            ],
            "subfolder": "Комиксы",
            "priority": 40,
        },
    ],
}


# ─── Уровень 2: Сигнатуры содержимого (content-based) ────────────────────────

# Магические байты и сигнатуры для определения типа файла по содержимому
CONTENT_SIGNATURES: list[dict] = [
    {
        "name": "PDF",
        "bytes": [b"%PDF"],
        "offset": 0,
        "category": "Docs",
        "subfolder": None,
    },
    {
        "name": "ZIP",
        "bytes": [b"PK\x03\x04"],
        "offset": 0,
        "category": "Archives",
        "subfolder": None,
    },
    {
        "name": "RAR",
        "bytes": [b"Rar!\x1a\x07"],
        "offset": 0,
        "category": "Archives",
        "subfolder": None,
    },
    {
        "name": "GZIP",
        "bytes": [b"\x1f\x8b"],
        "offset": 0,
        "category": "Archives",
        "subfolder": None,
    },
    {
        "name": "PNG",
        "bytes": [b"\x89PNG"],
        "offset": 0,
        "category": "Images_Web",
        "subfolder": None,
    },
    {
        "name": "JPEG",
        "bytes": [b"\xff\xd8\xff"],
        "offset": 0,
        "category": "Images_Web",
        "subfolder": None,
    },
    {
        "name": "GIF",
        "bytes": [b"GIF8"],
        "offset": 0,
        "category": "Images_Web",
        "subfolder": None,
    },
    {
        "name": "WEBP",
        "bytes": [b"RIFF", b"WEBP"],
        "offset": 0,
        "category": "Images_Web",
        "subfolder": None,
    },
    {
        "name": "BMP",
        "bytes": [b"BM"],
        "offset": 0,
        "category": "Images_Web",
        "subfolder": None,
    },
    {
        "name": "MP4",
        "bytes": [b"\x00\x00\x00\x18ftypmp42", b"\x00\x00\x00\x1cftypmp42"],
        "offset": 0,
        "category": "Video_Source",
        "subfolder": None,
    },
    {
        "name": "AVI",
        "bytes": [b"RIFF", b"AVI "],
        "offset": 0,
        "category": "Video_Source",
        "subfolder": None,
    },
    {
        "name": "MKV",
        "bytes": [b"\x1a\x45\xdf\xa3"],
        "offset": 0,
        "category": "Video_Source",
        "subfolder": None,
    },
    {
        "name": "MP3",
        "bytes": [b"ID3"],
        "offset": 0,
        "category": "Audio_Pro",
        "subfolder": None,
    },
    {
        "name": "FLAC",
        "bytes": [b"fLaC"],
        "offset": 0,
        "category": "Audio_Pro",
        "subfolder": None,
    },
    {
        "name": "OGG",
        "bytes": [b"OggS"],
        "offset": 0,
        "category": "Audio_Pro",
        "subfolder": None,
    },
    {
        "name": "WAV",
        "bytes": [b"RIFF", b"WAVE"],
        "offset": 0,
        "category": "Audio_Pro",
        "subfolder": None,
    },
    {
        "name": "TIFF",
        "bytes": [b"MM\x00\x2a", b"II\x2a\x00"],
        "offset": 0,
        "category": "Photos_RAW",
        "subfolder": None,
    },
    {
        "name": "EXE",
        "bytes": [b"MZ"],
        "offset": 0,
        "category": "Apps",
        "subfolder": None,
    },
    {
        "name": "MSI",
        "bytes": [b"\xd0\xcf\x11\xe0"],
        "offset": 0,
        "category": "Apps",
        "subfolder": None,
    },
]


def read_file_header(file_path: str, num_bytes: int = 32) -> Optional[bytes]:
    """Читает первые num_bytes байт файла для анализа сигнатуры."""
    try:
        with open(file_path, "rb") as f:
            return f.read(num_bytes)
    except (OSError, PermissionError):
        return None


def classify_by_content_signature(file_path: str) -> Optional[dict]:
    """
    Классификация файла по магическим байтам (content signature).

    Полезна, когда у файла нет расширения или оно не соответствует содержимому.

    Args:
        file_path: Путь к файлу

    Returns:
        dict с ключами 'category' и 'subfolder' или None
    """
    header = read_file_header(file_path, 32)
    if header is None:
        return None

    for sig in CONTENT_SIGNATURES:
        match = True
        for i, expected_bytes in enumerate(sig["bytes"]):
            offset = sig.get("offset", 0) + i * len(expected_bytes)
            actual = header[offset:offset + len(expected_bytes)]
            if actual != expected_bytes:
                match = False
                break

        if match:
            logger.debug("Контент-сигнатура: %s → %s", sig["name"], sig["category"])
            return {
                "category": sig["category"],
                "subfolder": sig["subfolder"],
            }

    return None


def classify_by_semantic_pattern(filename: str) -> Optional[dict]:
    """
    Классификация файла по семантическим паттернам в имени.

    Анализирует имя файла на наличие ключевых слов и паттернов,
    определяющих подкатегорию (Договоры, Счета, Скриншоты и т.д.).

    Args:
        filename: Имя файла (без пути)

    Returns:
        dict с ключами 'category', 'subfolder' и 'priority' или None
    """
    name_lower = filename.lower()
    name_no_ext = os.path.splitext(name_lower)[0]

    best_match = None
    best_priority = 0

    for category, patterns_list in SEMANTIC_PATTERNS.items():
        for pattern_group in patterns_list:
            for pattern in pattern_group["patterns"]:
                try:
                    if re.search(pattern, name_no_ext, re.IGNORECASE):
                        priority = pattern_group.get("priority", 50)
                        if priority > best_priority:
                            best_priority = priority
                            best_match = {
                                "category": category,
                                "subfolder": pattern_group.get("subfolder"),
                                "priority": priority,
                            }
                            break
                except re.error:
                    continue

    if best_match:
        logger.debug("Семантический паттерн: '%s' → %s/%s (priority=%d)",
                     filename, best_match["category"],
                     best_match.get("subfolder", "-"), best_match["priority"])

    return best_match


def classify_by_date_pattern(filename: str) -> Optional[dict]:
    """
    Определяет, содержит ли имя файла дату, и возвращает подпапку с датой.

    Примеры:
      "IMG_2025_06_15.jpg" → {"category": "Photos_RAW", "subfolder": "2025-06"}
      "Screenshot_2025-06-15.png" → {"category": "Images_Web", "subfolder": "2025-06"}
      "video_20250615.mp4" → {"category": "Video_Source", "subfolder": "2025-06"}

    Args:
        filename: Имя файла

    Returns:
        dict с 'category' и 'subfolder' (год-месяц) или None
    """
    name_no_ext = os.path.splitext(filename)[0]

    # Паттерны дат в имени файла
    date_patterns = [
        # 2025_06_15, 2025-06-15, 2025.06.15
        (r"(19|20)\d{2}[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])", 0, 1),
        # 20250615 (без разделителей)
        (r"(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])", 0, 1),
        # 15_06_2025, 15-06-2025 (европейский формат)
        (r"(0[1-9]|[12]\d|3[01])[-_.]?(0[1-9]|1[0-2])[-_.]?(19|20)\d{2}", 2, 1),
    ]

    for pattern, year_group, month_group in date_patterns:
        match = re.search(pattern, name_no_ext)
        if match:
            year = match.group(year_group)
            month = match.group(month_group)
            date_folder = f"{year}-{month}"

            # Определяем категорию по префиксу
            prefix = name_no_ext[:4].lower()
            if prefix in ("img", "dsc", "pict", "phot"):
                return {"category": "Photos_RAW", "subfolder": date_folder}
            elif prefix in ("scr", "snip"):
                return {"category": "Images_Web", "subfolder": date_folder}
            elif prefix in ("vid", "mov", "clip"):
                return {"category": "Video_Source", "subfolder": date_folder}
            elif prefix in ("rec", "voic", "audi"):
                return {"category": "Audio_Pro", "subfolder": date_folder}
            else:
                # Универсальная категория по расширению (будет уточнено позже)
                return {"category": None, "subfolder": date_folder}

    return None


def classify_by_name_patterns(filename: str, name_patterns: dict) -> Optional[str]:
    """
    Классификация по name_patterns из config.json (уровень 3).

    Args:
        filename: Имя файла
        name_patterns: Словарь {category: [keywords]}

    Returns:
        Название категории или None
    """
    name_lower = filename.lower()
    for category, patterns in name_patterns.items():
        if any(p.lower() in name_lower for p in patterns):
            return category
    return None


def ai_classify(
    filename: str,
    file_path: Optional[str] = None,
    name_patterns: Optional[dict] = None,
) -> Optional[dict]:
    """
    Полная ИИ-классификация файла по всем уровням.

    Порядок проверки:
    1. Семантические паттерны в имени (самые точные)
    2. Дата в имени файла
    3. name_patterns из config.json
    4. Контент-сигнатуры (магические байты) — если есть file_path

    Args:
        filename: Имя файла
        file_path: Полный путь к файлу (для контент-анализа)
        name_patterns: Дополнительные паттерны из config.json

    Returns:
        dict с ключами 'category' и 'subfolder' или None
    """
    # Уровень 1: Семантические паттерны
    result = classify_by_semantic_pattern(filename)
    if result:
        return result

    # Уровень 1.5: Дата в имени
    date_result = classify_by_date_pattern(filename)
    if date_result and date_result.get("category"):
        return date_result

    # Уровень 2: name_patterns из config.json
    if name_patterns:
        category = classify_by_name_patterns(filename, name_patterns)
        if category:
            return {"category": category, "subfolder": None}

    # Уровень 3: Контент-сигнатуры (если есть доступ к файлу)
    if file_path and os.path.exists(file_path):
        content_result = classify_by_content_signature(file_path)
        if content_result:
            return content_result

    return None


def get_semantic_subfolder(category: str, filename: str) -> Optional[str]:
    """
    Определяет подпапку для файла на основе семантических паттернов.

    Args:
        category: Категория файла (например, "Docs")
        filename: Имя файла

    Returns:
        Название подпапки или None
    """
    result = classify_by_semantic_pattern(filename)
    if result and result["category"] == category:
        return result.get("subfolder")
    return None
