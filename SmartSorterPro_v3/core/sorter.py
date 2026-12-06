"""
Логика сортировки файлов по категориям.

Ключевые изменения относительно v2:
- os.rename → shutil.move (кросс-дисковое перемещение)
- MD5 → SHA256 fingerprint (многоуровневое хеширование)
- Вынесенные категории из config.json
- ИИ-классификация по семантическим паттернам и содержимому
"""

import os
import shutil
import datetime
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from .hasher import are_files_duplicates
from .config_loader import get_config
from ai.classifier import ai_classify, get_semantic_subfolder

logger = logging.getLogger("SmartSorterPro")

# Системные файлы, которые игнорируем
IGNORE_FILES = {'.DS_Store', 'Thumbs.db', 'desktop.ini'}


def move_file(src: str, dest: str) -> None:
    """
    Безопасное перемещение файла с поддержкой кросс-дисковых операций.

    Сначала пробует os.rename (быстро, атомарно на одном диске).
    Если файлы на разных дисках — использует shutil.move (копирование + удаление).

    Args:
        src: Исходный путь
        dest: Целевой путь

    Raises:
        OSError: При ошибках прав доступа, нехватке места и т.д.
    """
    try:
        os.rename(src, dest)
    except OSError:
        # Кросс-дисковое перемещение или другая ошибка
        shutil.move(src, dest)


def get_self_filenames() -> list[str]:
    """Возвращает список имён файлов, которые нельзя перемещать."""
    names = ["SmartSorterPro.exe", "SmartSorterPro.py", "sort_log.json"]
    try:
        if "__file__" in globals():
            names.append(os.path.basename(__file__))
    except Exception:
        pass
    try:
        if hasattr(os, 'sys') and hasattr(os.sys, 'executable'):
            names.append(os.path.basename(os.sys.executable))
    except Exception:
        pass
    return list(set(names))


def get_photo_date(file_path: str) -> str | None:
    """Пытается получить оригинальную дату создания фото из EXIF."""
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS
        with Image.open(file_path) as img:
            exif = img.getexif()
            if exif:
                for tag, value in exif.items():
                    decoded_tag = TAGS.get(tag, tag)
                    if decoded_tag in ("DateTime", "DateTimeOriginal"):
                        if value and isinstance(value, str) and len(value) >= 7:
                            return value[:7].replace(":", "-")
                try:
                    exif_data = exif.get_ifd(0x8769)
                    if exif_data:
                        dt_orig = exif_data.get(36867)
                        if dt_orig and isinstance(dt_orig, str) and len(dt_orig) >= 7:
                            return dt_orig[:7].replace(":", "-")
                except Exception:
                    pass
    except Exception:
        pass
    return None


def is_file_locked(file_path: str) -> bool:
    """Проверяет, занят ли файл другим процессом."""
    try:
        size1 = os.path.getsize(file_path)
        time.sleep(0.1)
        size2 = os.path.getsize(file_path)
        if size1 != size2:
            return True
    except OSError:
        return True

    try:
        with open(file_path, 'rb'):
            pass
        return False
    except (PermissionError, OSError):
        return True


def get_target_folder(base_path: str, category: str, aliases: dict) -> str:
    """
    Определяет имя целевой папки для категории.
    Приоритет: существующая папка-синоним > имя категории.
    """
    if category in aliases:
        for alias in aliases[category]:
            alias_path = os.path.join(base_path, alias)
            if os.path.isdir(alias_path):
                return alias
    return category


def sort_directory(
    directory_path: str,
    silent: bool = False,
    dry_run: bool = False,
    progress_callback=None,
    cancel_flag=None
) -> tuple[int, int, int, int]:
    """
    Основная функция сортировки файлов в указанной директории.

    Args:
        directory_path: Путь к директории для сортировки
        silent: Не логировать каждое действие
        dry_run: Режим анализа (без реального перемещения)
        progress_callback: Функция для обновления прогресса (0.0 - 1.0)
        cancel_flag: Ссылка на threading.Event для отмены операции

    Returns:
        tuple: (moved_count, error_count, skipped_count, duplicate_count)
    """
    if not directory_path or not os.path.exists(directory_path):
        return 0, 0, 0, 0

    # Загружаем конфигурацию
    config = get_config()
    extensions = config.get("extensions", {})
    folder_aliases = config.get("folder_aliases", {})
    date_sort_categories = set(config.get("date_sort_categories", []))
    name_patterns = config.get("name_patterns", {})
    sample_size = config.get("dedup", {}).get("sample_size_mb", 1) * 1024 * 1024

    moved_count = 0
    error_count = 0
    skipped_count = 0
    duplicate_count = 0
    moves_made = []

    try:
        items = [f for f in os.listdir(directory_path)
                 if os.path.isfile(os.path.join(directory_path, f))]
    except PermissionError as e:
        logger.error("Нет прав на чтение папки %s: %s", directory_path, e)
        return 0, 0, 0, 0
    except OSError as e:
        logger.error("Ошибка при чтении папки %s: %s", directory_path, e)
        return 0, 0, 0, 0

    total = len(items)
    prefix = "[АНАЛИЗ] " if dry_run else ""
    self_names = get_self_filenames()

    # Фаза 1: Сбор задач на перемещение
    move_tasks = []

    for idx, item in enumerate(items):
        # Проверка отмены
        if cancel_flag and cancel_flag.is_set():
            logger.info("Сортировка отменена пользователем.")
            break

        if item in IGNORE_FILES or item in self_names:
            continue

        item_path = os.path.join(directory_path, item)

        if not dry_run and is_file_locked(item_path):
            if not silent:
                logger.info("Файл занят, пропускаем: %s", item)
            skipped_count += 1
            continue

        target_category = None
        ai_subfolder = None
        item_lower = item.lower()

        # Приоритет 0: ИИ-классификация (семантические паттерны, даты, контент)
        ai_result = ai_classify(item, item_path, name_patterns)
        if ai_result:
            target_category = ai_result.get("category")
            ai_subfolder = ai_result.get("subfolder")
            if not silent:
                logger.info("ИИ-классификация: '%s' → %s%s",
                            item, target_category or "?",
                            f"/{ai_subfolder}" if ai_subfolder else "")

        # Приоритет 1: по маске имени (если ИИ не дал результата)
        if not target_category:
            for category, patterns in name_patterns.items():
                if any(p.lower() in item_lower for p in patterns):
                    target_category = category
                    break

        # Приоритет 2: по расширению
        if not target_category:
            _, ext = os.path.splitext(item)
            for category, exts in extensions.items():
                if ext.lower() in exts:
                    target_category = category
                    break

        # Определяем финальный путь
        if target_category:
            main_folder_name = get_target_folder(directory_path, target_category, folder_aliases)
            dest_path = os.path.join(directory_path, main_folder_name)

            # Если ИИ определил семантическую подпапку — используем её
            if ai_subfolder:
                dest_path = os.path.join(dest_path, ai_subfolder)
            elif target_category in date_sort_categories:
                file_date = None
                if target_category in ("Photos_RAW", "Images_Web"):
                    file_date = get_photo_date(item_path)

                if not file_date:
                    try:
                        mtime = os.path.getmtime(item_path)
                        file_date = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m")
                    except Exception:
                        file_date = datetime.datetime.now().strftime("%Y-%m")
                dest_path = os.path.join(dest_path, file_date)
        else:
            main_folder_name = "_Unsorted"
            dest_path = os.path.join(directory_path, main_folder_name)

        final_file_path = os.path.join(dest_path, item)

        move_tasks.append({
            'src': item_path,
            'dest_dir': dest_path,
            'dest_final': final_file_path,
            'item_name': item,
            'category': main_folder_name
        })

        if progress_callback and idx % 20 == 0 and total > 0:
            progress_callback(idx / total * 0.3)  # 30% на фазу анализа

    # Фаза 2: Группировка по конфликтам имён
    conflicts = {}
    ready_to_move = []

    for task in move_tasks:
        if not dry_run:
            os.makedirs(task['dest_dir'], exist_ok=True)

        if os.path.exists(task['dest_final']):
            key = task['dest_final']
            if key not in conflicts:
                conflicts[key] = []
            conflicts[key].append(task)
        else:
            ready_to_move.append(task)

    # Фаза 3: Обработка конфликтов (дубликаты через умный fingerprint)
    def check_duplicate(t):
        src = t['src']
        dest = t['dest_final']
        try:
            if os.path.getsize(src) != os.path.getsize(dest):
                return t, 'rename'

            # Используем многоуровневый fingerprint
            if are_files_duplicates(src, dest, sample_size):
                return t, 'delete'
            else:
                return t, 'rename'
        except Exception:
            return t, 'error'

    if conflicts:
        with ThreadPoolExecutor(max_workers=4) as executor:
            future_to_task = {}
            for dest, task_list in conflicts.items():
                for t in task_list:
                    future_to_task[executor.submit(check_duplicate, t)] = t

            done = 0
            total_futures = len(future_to_task)
            for future in as_completed(future_to_task):
                if cancel_flag and cancel_flag.is_set():
                    break

                t, action = future.result()
                done += 1
                if progress_callback and total_futures > 0:
                    progress_callback(0.3 + done / total_futures * 0.4)

                if action == 'delete':
                    duplicate_count += 1
                    if not dry_run:
                        try:
                            os.remove(t['src'])
                            moved_count += 1
                            if not silent:
                                logger.info("%sУдален (дубликат): %s", prefix, t['item_name'])
                        except Exception as e:
                            error_count += 1
                            logger.error("Ошибка удаления дубликата %s: %s", t['item_name'], e)
                    else:
                        moved_count += 1
                        if not silent:
                            logger.info("%sБудет удален (дубликат): %s", prefix, t['item_name'])

                elif action == 'rename':
                    base_name, ext_name = os.path.splitext(t['item_name'])
                    counter = 1
                    new_dest = t['dest_final']
                    while os.path.exists(new_dest):
                        new_name = f"{base_name}_{counter}{ext_name}"
                        new_dest = os.path.join(t['dest_dir'], new_name)
                        counter += 1

                    t['dest_final'] = new_dest
                    ready_to_move.append(t)
                    if counter > 1 and not silent:
                        logger.info("%sКонфликт имён: '%s' → '%s'",
                                    prefix, t['item_name'], os.path.basename(new_dest))
                else:
                    error_count += 1

    # Фаза 4: Перемещение файлов с shutil.move
    total_moves = len(ready_to_move)
    for idx, t in enumerate(ready_to_move):
        if cancel_flag and cancel_flag.is_set():
            logger.info("Сортировка отменена пользователем во время перемещения.")
            break

        try:
            if not dry_run:
                move_file(t['src'], t['dest_final'])
                moves_made.append([
                    os.path.relpath(t['src'], directory_path),
                    os.path.relpath(t['dest_final'], directory_path)
                ])

            moved_count += 1
            if not silent:
                action_word = "Будет перемещен" if dry_run else "Перемещен"
                logger.info("%s%s: %s → %s", prefix, action_word,
                            t['item_name'], os.path.relpath(t['dest_final'], directory_path))
        except Exception as e:
            error_count += 1
            logger.error("%sОшибка перемещения '%s': %s", prefix, t['item_name'], e)

        if progress_callback and total_moves > 0:
            progress_callback(0.7 + idx / total_moves * 0.3)

    if not silent:
        summary_word = "Анализ завершен" if dry_run else "Сортировка завершена"
        logger.info("%s: %d обработано, %d дубликатов, %d ошибок, %d пропущено",
            summary_word, moved_count, duplicate_count, error_count, skipped_count)

    if progress_callback:
        progress_callback(1.0)

    return moved_count, error_count, skipped_count, duplicate_count
