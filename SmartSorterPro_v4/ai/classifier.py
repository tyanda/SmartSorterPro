"""
ИИ-классификация файлов по содержимому и имени.

Многоуровневая система, работающая даже если расширение ничего не говорит:

Уровень 1 — Семантические паттерны в имени файла:
  "Договор_аренды.pdf" → Docs/Договоры
  "IMG_2025_06_15.jpg" → Photos/2025-06

Уровень 2 — Анализ содержимого (магические байты):
  PDF с определёнными маркерами → Docs
  ZIP с проектной структурой → Archives
"""

import logging
import os
import re
import zipfile
from typing import Optional

logger = logging.getLogger("SmartSorterPro")


# ─── Уровень 1: Семантические паттерны в имени файла ─────────────────────────

SEMANTIC_PATTERNS: dict[str, list[dict]] = {
    "Docs": [
        {
            "patterns": [
                r"договор", r"contract", r"соглашение", r"agreement",
                r"контракт", r"доп\.?\s*соглашение", r"additional\s*agreement",
            ],
            "subfolder": "Договоры",
            "priority": 90,
        },
        {
            "patterns": [
                r"invoice", r"счет", r"bill", r"payment", r"оплата",
                r"счет-фактура", r"invoice_\d+",
            ],
            "subfolder": "Счета",
            "priority": 85,
        },
        {
            "patterns": [
                r"(?<![а-яёa-z0-9])акт(?![а-яёa-z0-9])", r"(?<![а-яёa-z0-9])act(?![а-яёa-z0-9])", r"накладная", r"waybill", r"приемка",
                r"acceptance", r"certificate",
            ],
            "subfolder": "Акты",
            "priority": 80,
        },
        {
            "patterns": [
                r"report", r"отчет", r"отчёт", r"summary", r"резюме",
                r"analytics", r"аналитика", r"dashboard",
            ],
            "subfolder": "Отчеты",
            "priority": 75,
        },
        {
            "patterns": [
                r"presentation", r"презентация", r"pitch", r"demo",
                r"slide", r"слайд", r"deck",
            ],
            "subfolder": "Презентации",
            "priority": 65,
        },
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
                r"(?<![а-яёa-z0-9])(?:meme|мем)(?![а-яёa-z0-9])",
                r"(?<![a-z0-9])(?:tumblr|pinterest|instagram|insta)(?![a-z0-9])",
            ],
            "subfolder": "Мемы_Соцсети",
            # Explicit social-platform names are more specific than generic
            # video words such as "export" or "render".
            "priority": 55,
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
                r"sample", r"сэмпл", r"loop", r"луп", r"музык",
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

CONTENT_SIGNATURES: list[dict] = [
    {"name": "PDF", "bytes": [b"%PDF"], "offset": 0, "category": "Docs", "subfolder": None},
    {"name": "ZIP", "bytes": [b"PK\x03\x04"], "offset": 0, "category": "Archives", "subfolder": None},
    {"name": "RAR", "bytes": [b"Rar!\x1a\x07"], "offset": 0, "category": "Archives", "subfolder": None},
    {"name": "GZIP", "bytes": [b"\x1f\x8b"], "offset": 0, "category": "Archives", "subfolder": None},
    {"name": "PNG", "bytes": [b"\x89PNG"], "offset": 0, "category": "Images_Web", "subfolder": None},
    {"name": "JPEG", "bytes": [b"\xff\xd8\xff"], "offset": 0, "category": "Images_Web", "subfolder": None},
    {"name": "GIF", "bytes": [b"GIF8"], "offset": 0, "category": "Images_Web", "subfolder": None},
    {"name": "WEBP", "parts": [(0, b"RIFF"), (8, b"WEBP")], "category": "Images_Web", "subfolder": None},
    {"name": "BMP", "bytes": [b"BM"], "offset": 0, "category": "Images_Web", "subfolder": None},
    {"name": "MP4", "alternatives": [b"\x00\x00\x00\x18ftypmp42", b"\x00\x00\x00\x1cftypmp42"], "category": "Video_Source", "subfolder": None},
    {"name": "AVI", "parts": [(0, b"RIFF"), (8, b"AVI ")], "category": "Video_Source", "subfolder": None},
    {"name": "MKV", "bytes": [b"\x1a\x45\xdf\xa3"], "offset": 0, "category": "Video_Source", "subfolder": None},
    {"name": "MP3", "bytes": [b"ID3"], "offset": 0, "category": "Audio_Pro", "subfolder": None},
    {"name": "FLAC", "bytes": [b"fLaC"], "offset": 0, "category": "Audio_Pro", "subfolder": None},
    {"name": "OGG", "bytes": [b"OggS"], "offset": 0, "category": "Audio_Pro", "subfolder": None},
    {"name": "WAV", "parts": [(0, b"RIFF"), (8, b"WAVE")], "category": "Audio_Pro", "subfolder": None},
    {"name": "TIFF", "alternatives": [b"MM\x00\x2a", b"II\x2a\x00"], "category": "Photos_RAW", "subfolder": None},
    {"name": "EXE", "bytes": [b"MZ"], "offset": 0, "category": "Apps", "subfolder": None},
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

    # OOXML-документы используют ZIP-контейнер, поэтому одной PK-сигнатуры
    # недостаточно: отличаем Office от обычных архивов по внутренней структуре.
    if zipfile.is_zipfile(file_path):
        try:
            with zipfile.ZipFile(file_path) as archive:
                names = set(archive.namelist())
            if "[Content_Types].xml" in names:
                if any(name.startswith("word/") for name in names):
                    return {"category": "Docs", "subfolder": None}
                if any(name.startswith("xl/") for name in names):
                    return {"category": "Docs", "subfolder": None}
                if any(name.startswith("ppt/") for name in names):
                    return {"category": "Docs", "subfolder": None}
        except (OSError, zipfile.BadZipFile):
            pass

    for sig in CONTENT_SIGNATURES:
        if "alternatives" in sig:
            # Mutually exclusive magic headers (e.g. TIFF byte order and MP4 box lengths).
            match = any(header.startswith(candidate) for candidate in sig["alternatives"])
        elif "parts" in sig:
            # RIFF containers store their form type after the 4-byte size field.
            match = all(
                header[offset : offset + len(expected)] == expected
                for offset, expected in sig["parts"]
            )
        else:
            expected = sig["bytes"][0]
            offset = sig.get("offset", 0)
            match = header[offset : offset + len(expected)] == expected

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
    определяет подкатегорию (например, "Договоры", "Счета").

    Args:
        filename: Имя файла (без пути)

    Returns:
        dict с ключами 'category', 'subfolder' и 'priority' или None
    """
    name_lower = filename.lower()

    best_match = None
    best_priority = -1

    for category, patterns_list in SEMANTIC_PATTERNS.items():
        for pattern_group in patterns_list:
            for pattern in pattern_group["patterns"]:
                try:
                    if re.search(pattern, name_lower):
                        priority = pattern_group.get("priority", 0)
                        if priority > best_priority:
                            best_priority = priority
                            best_match = {
                                "category": category,
                                "subfolder": pattern_group.get("subfolder"),
                                "priority": priority,
                            }
                        break  # Нашли совпадение в этой группе
                except re.error:
                    continue

    return best_match


def classify_by_date_pattern(filename: str) -> Optional[dict]:
    """
    Классификация по дате в имени файла.

    Определяет, содержит ли имя файла дату (например, IMG_2025_06_15.jpg).

    Args:
        filename: Имя файла

    Returns:
        dict с ключами 'category' и 'subfolder' или None
    """
    # A date alone is not evidence that an arbitrary file is a photo.
    # Restrict photo-date heuristics to image formats; otherwise a dated TXT/PDF
    # can be routed into Photos_RAW before its content signature/extension is checked.
    extension = os.path.splitext(filename)[1].lower()
    image_extensions = {
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff",
        ".heic", ".raw", ".cr2", ".cr3", ".nef", ".arw", ".dng",
    }
    document_extensions = {
        ".pdf", ".txt", ".doc", ".docx", ".odt", ".rtf", ".xls", ".xlsx",
        ".ods", ".csv", ".ppt", ".pptx",
    }

    name_lower = filename.lower()
    photo_date_patterns = [
        r"(19|20)\d{2}[-_\.](0[1-9]|1[0-2])[-_\.](0[1-9]|[12]\d|3[01])",
        r"(0[1-9]|[12]\d|3[01])[-_\.](0[1-9]|1[0-2])[-_\.](19|20)\d{2}",
    ]
    if extension in image_extensions and any(
        re.search(pattern, name_lower) for pattern in photo_date_patterns
    ):
        return {"category": "Photos_RAW", "subfolder": None}

    # Year-month naming is a weak document hint, so apply it only to
    # recognized document formats rather than audio/video/archive files.
    document_date_pattern = r"(19|20)\d{2}[-_\.](0[1-9]|1[0-2])"
    if extension in document_extensions and re.search(document_date_pattern, name_lower):
        return {"category": "Docs", "subfolder": None}

    return None


def ai_classify(filename: str, file_path: str, name_patterns: dict, settings: Optional[dict] = None) -> Optional[dict]:
    """
    Многоуровневая ИИ-классификация файла.

    Уровень 1: Семантические паттерны в имени
    Уровень 2: Паттерны дат в имени
    Уровень 3: Сигнатуры содержимого (магические байты)
    Уровень 4: Паттерны из config.json (name_patterns)

    Args:
        filename: Имя файла
        file_path: Полный путь к файлу
        name_patterns: Паттерны из конфига

    Returns:
        dict с ключами 'category' и 'subfolder' или None
    """
    settings = settings or {}
    # Уровень 1: Семантические паттерны
    if settings.get("use_semantic_patterns", True):
        result = classify_by_semantic_pattern(filename)
        if result:
            return result

    # Уровень 2: Паттерны дат
    if settings.get("use_date_patterns", True):
        result = classify_by_date_pattern(filename)
        if result:
            return result

    # Уровень 3: Сигнатуры содержимого
    if settings.get("use_content_signatures", True):
        result = classify_by_content_signature(file_path)
        if result:
            return result

    # Уровень 4: Паттерны из config.json
    name_lower = filename.lower()
    for category, patterns in name_patterns.items():
        if any(p.lower() in name_lower for p in patterns):
            return {"category": category, "subfolder": None}

    return None
