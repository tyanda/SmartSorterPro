"""
Умное хеширование файлов для дедупликации.

Многоуровневый fingerprint с BLAKE2b (быстрее SHA256):
1. Размер файла (мгновенно)
2. Первые N МБ + последние N МБ (быстро)
3. Полный BLAKE2b (только если partial совпал)
"""

import hashlib
import logging
import os

logger = logging.getLogger("SmartSorterPro")

# Размер сэмпла для частичного хеширования (1 МБ)
DEFAULT_SAMPLE_SIZE = 1024 * 1024

# Размер чанка для полного хеширования (64 КБ)
FULL_HASH_CHUNK_SIZE = 65536


def get_file_fingerprint(file_path: str, sample_size: int = DEFAULT_SAMPLE_SIZE) -> dict | None:
    """
    Быстрый fingerprint файла для первичной дедупликации.

    Использует BLAKE2b (быстрее SHA256 на 30-40%).

    Уровни проверки:
    1. Размер файла
    2. BLAKE2b первых sample_size байт + последних sample_size байт

    Args:
        file_path: Путь к файлу
        sample_size: Размер сэмпла в байтах (по умолчанию 1 МБ)

    Returns:
        dict с ключами 'size' и 'partial_hash', или None при ошибке
    """
    try:
        stat = os.stat(file_path)
        size = stat.st_size

        h = hashlib.blake2b(digest_size=16)

        with open(file_path, "rb") as f:
            # Читаем первые sample_size байт
            head = f.read(sample_size)
            h.update(head)

            # Если файл больше 2*sample_size, читаем ещё и хвост
            if size > sample_size * 2:
                f.seek(-sample_size, os.SEEK_END)
                tail = f.read(sample_size)
                h.update(tail)
            elif size > sample_size:
                # Файл больше sample_size, но меньше 2*sample_size
                remaining = size - sample_size
                f.seek(-remaining, os.SEEK_END)
                tail = f.read(remaining)
                h.update(tail)

        return {
            "size": size,
            "partial_hash": h.hexdigest(),
        }
    except (OSError, PermissionError) as e:
        logger.error("Ошибка чтения файла для fingerprint: %s — %s", file_path, e)
        return None


def compute_full_hash(file_path: str) -> str | None:
    """
    Полный BLAKE2b файла (тяжёлая операция для больших файлов).

    Вызывается ТОЛЬКО если размер и partial_hash совпали.

    Args:
        file_path: Путь к файлу

    Returns:
        BLAKE2b hexdigest или None при ошибке
    """
    h = hashlib.blake2b()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(FULL_HASH_CHUNK_SIZE), b""):
                h.update(chunk)
        return h.hexdigest()
    except (OSError, PermissionError) as e:
        logger.error("Ошибка вычисления полного хеша: %s — %s", file_path, e)
        return None


def are_files_duplicates(
    src_path: str, dest_path: str, sample_size: int = DEFAULT_SAMPLE_SIZE
) -> bool:
    """
    Проверка двух файлов на дубликат с использованием многоуровневого fingerprint.

    Алгоритм:
    1. Сравнить размеры (мгновенно)
    2. Сравнить partial_hash (быстро)
    3. Если совпало — вычислить полный BLAKE2b (только для подтверждения)

    Args:
        src_path: Путь к исходному файлу
        dest_path: Путь к целевому файлу
        sample_size: Размер сэмпла для частичного хеша

    Returns:
        True если файлы идентичны, False в противном случае
    """
    # Уровень 1: размер
    try:
        src_size = os.path.getsize(src_path)
        dest_size = os.path.getsize(dest_path)
    except OSError as e:
        logger.error("Ошибка получения размера файла: %s", e)
        return False

    if src_size != dest_size:
        return False

    # Уровень 2: частичный хеш
    src_fp = get_file_fingerprint(src_path, sample_size)
    dest_fp = get_file_fingerprint(dest_path, sample_size)

    if src_fp is None or dest_fp is None:
        return False

    if src_fp["partial_hash"] != dest_fp["partial_hash"]:
        return False

    # Уровень 3: полный хеш (только если partial совпал)
    src_full = compute_full_hash(src_path)
    dest_full = compute_full_hash(dest_path)

    if src_full is None or dest_full is None:
        return False

    return src_full == dest_full
