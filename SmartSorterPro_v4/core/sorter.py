"""
Логика сортировки файлов по категориям.

Ключевые возможности:
- shutil.move для кросс-дискового перемещения
- BLAKE2b fingerprint для дедупликации
- ИИ-классификация (семантические паттерны + сигнатуры содержимого)
- Проверка блокировки файлов
- HEIC поддержка через pillow_heif
- Отмена операции через threading.Event
"""

import datetime
import logging
import os
import shutil
import stat
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed

from .hasher import are_files_duplicates
from .config_loader import get_config
from .path_utils import UnsafePathError, safe_join_under_root, is_reparse_point
from .operation_lock import filesystem_operation
from ai.classifier import ai_classify
from utils.file_utils import is_file_locked, get_self_filenames, get_file_date

logger = logging.getLogger("SmartSorterPro")

# Системные файлы, которые игнорируем
IGNORE_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}

PROJECT_CONFIG_FILES = {
    "package.json",
    "pyproject.toml",
    "setup.py",
    "cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "composer.json",
    "gemfile",
    "cmakelists.txt",
}
PROJECT_FILE_EXTENSIONS = {
    ".sln", ".slnx", ".csproj", ".vbproj", ".fsproj",
    ".flp", ".als", ".logicx", ".cpr",
    ".prproj", ".aep", ".blend", ".uproject",
}
PROJECT_DIRECTORY_EXTENSIONS = {".logicx", ".xcodeproj", ".xcworkspace"}


def _scan_project_directory(directory_path: str):
    """Одним проходом ищет прямые признаки проекта и возвращает файлы/папки."""
    files = []
    directories = []
    marker = None
    with os.scandir(directory_path) as entries:
        for entry in entries:
            lower_name = entry.name.lower()
            try:
                entry_stat = entry.stat(follow_symlinks=False)
            except OSError:
                continue
            if is_reparse_point(entry.path, entry_stat):
                logger.warning("Reparse point пропущен: %s", entry.path)
                continue
            is_dir = entry.is_dir(follow_symlinks=False)
            is_file = entry.is_file(follow_symlinks=False)
            if is_file:
                files.append(entry.name)
            if is_dir:
                directories.append(os.path.join(directory_path, entry.name))

            if marker is None:
                if lower_name == ".git" and (is_dir or is_file):
                    marker = ".git"
                elif is_file and lower_name in PROJECT_CONFIG_FILES:
                    marker = entry.name
                elif (is_file or is_dir) and os.path.splitext(lower_name)[1] in PROJECT_FILE_EXTENSIONS:
                    marker = entry.name
                elif is_dir and os.path.splitext(lower_name)[1] in PROJECT_DIRECTORY_EXTENSIONS:
                    marker = entry.name
    return marker, files, directories


def move_file(src: str, dest: str) -> None:
    """
    Безопасное перемещение файла с поддержкой кросс-дисковых операций.

    Сначала пробует атомарную жёсткую ссылку для перемещения на одном диске.
    Для другого диска копирует во временный файл в папке назначения, затем
    публикует его жёсткой ссылкой без перезаписи.

    Args:
        src: Исходный путь
        dest: Целевой путь

    Raises:
        OSError: При ошибках прав доступа, нехватке места и т.д.
    """
    if is_reparse_point(src):
        raise OSError(f"Исходный symlink/reparse point запрещён: {src}")
    try:
        source_info = os.stat(src, follow_symlinks=False)
    except OSError as exc:
        raise FileNotFoundError(f"Исходный файл недоступен: {src}") from exc
    if is_reparse_point(src, source_info) or not stat.S_ISREG(source_info.st_mode):
        raise OSError(f"Исходный объект не является обычным файлом: {src}")
    if os.path.lexists(dest):
        raise FileExistsError(f"Файл назначения уже существует: {dest}")
    try:
        os.link(src, dest, follow_symlinks=False)
    except FileExistsError:
        raise
    except OSError:
        dest_dir = os.path.dirname(os.path.abspath(dest))
        temp_path = None
        temp_fd = None
        try:
            temp_fd, temp_path = tempfile.mkstemp(
                prefix=f".{os.path.basename(dest)}.", suffix=".tmp", dir=dest_dir
            )
            with os.fdopen(temp_fd, "wb") as target:
                temp_fd = None
                source_fd = os.open(
                    src,
                    os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0),
                )
                with os.fdopen(source_fd, "rb") as source:
                    opened_info = os.fstat(source.fileno())
                    if (opened_info.st_dev, opened_info.st_ino) != (source_info.st_dev, source_info.st_ino):
                        raise OSError("Исходный файл изменился во время открытия")
                    if is_reparse_point(src):
                        raise OSError("Исходный путь стал symlink/reparse point")
                    shutil.copyfileobj(source, target)
                target.flush()
                os.fsync(target.fileno())
            shutil.copystat(src, temp_path)
            current_info = os.stat(src, follow_symlinks=False)
            if is_reparse_point(src, current_info) or (current_info.st_dev, current_info.st_ino) != (source_info.st_dev, source_info.st_ino):
                raise OSError("Исходный путь изменился во время копирования")
            # Hard-link publication is atomic and fails if dest already exists.
            os.link(temp_path, dest)
        except Exception as copy_error:
            if temp_fd is not None:
                os.close(temp_fd)
            cleanup_error = None
            if temp_path is not None:
                try:
                    os.unlink(temp_path)
                except FileNotFoundError:
                    pass
                except OSError as e:
                    cleanup_error = e

            if cleanup_error is not None:
                raise OSError(
                    f"Не удалось очистить временный файл при переносе "
                    f"'{src}' → '{dest}': {cleanup_error}. Исходный файл сохранён."
                ) from copy_error
            if isinstance(copy_error, FileExistsError):
                raise FileExistsError(
                    f"Файл назначения '{dest}' появился во время переноса; "
                    f"исходный файл '{src}' сохранён."
                ) from copy_error
            raise OSError(
                f"Не удалось безопасно перенести '{src}' → '{dest}'; "
                f"временный файл очищен, исходник сохранён: {copy_error}"
            ) from copy_error
        try:
            os.unlink(temp_path)
        except OSError as e:
            raise OSError(
                f"Файл '{dest}' опубликован, но временный файл '{temp_path}' "
                f"не удалось удалить. Исходник '{src}' сохранён."
            ) from e
    else:
        published_info = os.stat(dest, follow_symlinks=False)
        current_info = os.stat(src, follow_symlinks=False)
        if is_reparse_point(src, current_info) or (current_info.st_dev, current_info.st_ino) != (source_info.st_dev, source_info.st_ino):
            destination_now = os.stat(dest, follow_symlinks=False)
            if (destination_now.st_dev, destination_now.st_ino) == (published_info.st_dev, published_info.st_ino):
                os.unlink(dest)
            raise OSError("Исходный путь изменился при создании жёсткой ссылки; операция отменена")

    try:
        current_info = os.stat(src, follow_symlinks=False)
        if is_reparse_point(src, current_info) or (current_info.st_dev, current_info.st_ino) != (source_info.st_dev, source_info.st_ino):
            raise OSError("Исходный путь изменился после публикации назначения; оба объекта сохранены")
        os.unlink(src)
    except OSError as e:
        # Назначение уже готово. Оставляем оба имени и явно сообщаем об этом:
        # автоматическая очистка могла бы удалить файл, уже заменённый другим процессом.
        raise OSError(
            f"Файл назначения '{dest}' создан, но исходный файл '{src}' "
            "не удалось удалить. Оба файла сохранены; требуется ручная проверка."
        ) from e


def get_target_folder(base_path: str, category: str, aliases: dict) -> str:
    """
    Определяет имя целевой папки для категории.
    Приоритет: безопасная существующая папка-синоним > имя категории.
    """
    safe_join_under_root(base_path, category)

    alias_values = aliases.get(category, []) if isinstance(aliases, dict) else []
    if not isinstance(alias_values, (list, tuple)):
        alias_values = []

    for alias in alias_values:
        try:
            alias_path = safe_join_under_root(base_path, alias)
        except UnsafePathError:
            logger.warning("Небезопасный псевдоним папки пропущен: %r", alias)
            continue
        if os.path.isdir(alias_path):
            return alias
    return category


def _sort_directory_unlocked(
    directory_path: str,
    silent: bool = False,
    dry_run: bool = False,
    progress_callback=None,
    cancel_flag=None,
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
    if not directory_path or not os.path.isdir(directory_path):
        return 0, 1, 0, 0
    if is_reparse_point(directory_path):
        logger.warning("Корневая папка является symlink/reparse point и не будет обработана: %s", directory_path)
        return 0, 0, 1, 0

    # Загружаем конфигурацию
    config = get_config()
    extensions = config.get("extensions", {})
    folder_aliases = config.get("folder_aliases", {})
    date_sort_categories = set(config.get("date_sort_categories", []))
    name_patterns = config.get("name_patterns", {})
    sample_size = config.get("dedup", {}).get("sample_size_mb", 1) * 1024 * 1024
    ai_enabled = config.get("ai_classification", {}).get("enabled", True)
    protect_projects = config.get("protect_projects", True)

    moved_count = 0
    error_count = 0
    skipped_count = 0
    duplicate_count = 0
    duplicate_tasks = []

    try:
        selected_marker, items, child_directories = _scan_project_directory(directory_path)
    except PermissionError as e:
        logger.error("Нет прав на чтение папки %s: %s", directory_path, e)
        return 0, 0, 0, 0
    except OSError as e:
        logger.error("Ошибка при чтении папки %s: %s", directory_path, e)
        return 0, 0, 0, 0

    prefix = "[АНАЛИЗ] " if dry_run else ""
    if protect_projects:
        # Проверяем выбранную папку и родителей: вложенная папка тоже часть проекта.
        # Resolve the selected directory before walking parents. A symlink may
        # point into a project whose real ancestors are outside the lexical path.
        resolved_directory = os.path.realpath(directory_path)
        candidate = resolved_directory
        selected_resolved = resolved_directory
        while candidate:
            marker = selected_marker if candidate == selected_resolved else None
            if marker is None and candidate != selected_resolved:
                try:
                    marker, _, _ = _scan_project_directory(candidate)
                except OSError:
                    marker = None
            if marker:
                logger.info(
                    "%sПроект пропущен целиком: %s (признак: %s)",
                    prefix,
                    candidate,
                    marker,
                )
                return 0, 0, 1, 0
            parent = os.path.dirname(candidate)
            if parent == candidate:
                break
            candidate = parent

        # Сортировщик работает только с файлами выбранного уровня. Проверяем его
        # непосредственные подпапки, но внутрь обнаруженных проектов не заходим.
        for child_path in child_directories:
            try:
                child_marker, _, _ = _scan_project_directory(child_path)
            except OSError:
                continue
            if child_marker:
                skipped_count += 1
                logger.info(
                    "%sПроектная папка пропущена: %s (признак: %s)",
                    prefix,
                    child_path,
                    child_marker,
                )

    total = len(items)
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
        if is_reparse_point(item_path) or not os.path.isfile(item_path):
            skipped_count += 1
            logger.warning("Исходный объект изменился или не является обычным файлом; пропущен: %s", item_path)
            continue

        if not dry_run and is_file_locked(item_path):
            if not silent:
                logger.info("Файл занят, пропускаем: %s", item)
            skipped_count += 1
            continue

        target_category = None
        ai_subfolder = None
        item_lower = item.lower()

        # Приоритет 0: ИИ-классификация (семантические паттерны, даты, контент)
        if ai_enabled:
            ai_settings = config.get("ai_classification", {})
            ai_result = ai_classify(item, item_path, name_patterns, ai_settings)
            if ai_result:
                target_category = ai_result.get("category")
                ai_subfolder = ai_result.get("subfolder")
                if not silent:
                    logger.info(
                        "ИИ-классификация: '%s' → %s%s",
                        item,
                        target_category or "?",
                        f"/{ai_subfolder}" if ai_subfolder else "",
                    )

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

        # Определяем путь только из безопасных компонентов.
        try:
            if target_category:
                main_folder_name = get_target_folder(
                    directory_path, target_category, folder_aliases
                )
                dest_parts = [main_folder_name]
                if ai_subfolder:
                    dest_parts.append(ai_subfolder)
                elif target_category in date_sort_categories:
                    dest_parts.append(get_file_date(item_path))
            else:
                main_folder_name = "_Unsorted"
                dest_parts = [main_folder_name]

            dest_path = safe_join_under_root(directory_path, *dest_parts)
            final_file_path = safe_join_under_root(directory_path, *dest_parts, item)
        except UnsafePathError as e:
            error_count += 1
            logger.error("Небезопасный путь назначения для '%s': %s", item, e)
            continue

        move_tasks.append(
            {
                "src": item_path,
                "dest_dir": dest_path,
                "dest_final": final_file_path,
                "dest_parts": dest_parts,
                "item_name": item,
                "category": main_folder_name,
            }
        )

        if progress_callback and idx % 20 == 0 and total > 0:
            progress_callback(idx / total * 0.3)  # 30% на фазу анализа

    # До публикации журнала отмена безопасна: файловая система ещё не менялась.
    if cancel_flag and cancel_flag.is_set():
        logger.info("Сортировка отменена до публикации журнала; план отброшен.")
        return moved_count, error_count, skipped_count, duplicate_count

    # Фаза 2: Группировка по конфликтам имён
    conflicts = {}
    ready_to_move = []

    for task in move_tasks:
        if cancel_flag and cancel_flag.is_set():
            logger.info("Сортировка отменена до публикации журнала; план отброшен.")
            return moved_count, error_count, skipped_count, duplicate_count
        try:
            task["dest_dir"] = safe_join_under_root(
                directory_path, *task["dest_parts"]
            )
            task["dest_final"] = safe_join_under_root(
                directory_path, *task["dest_parts"], os.path.basename(task["dest_final"])
            )
        except UnsafePathError as e:
            error_count += 1
            logger.error("Путь назначения для '%s' заблокирован: %s", task["item_name"], e)
            continue

        if os.path.lexists(task["dest_final"]):
            key = task["dest_final"]
            if key not in conflicts:
                conflicts[key] = []
            conflicts[key].append(task)
        else:
            ready_to_move.append(task)

    # Фаза 3: Обработка конфликтов (дубликаты через умный fingerprint)
    def check_duplicate(t):
        src = t["src"]
        dest = t["dest_final"]
        try:
            if os.path.getsize(src) != os.path.getsize(dest):
                return t, "rename"

            # Используем многоуровневый fingerprint
            is_duplicate = are_files_duplicates(src, dest, sample_size, cancel_flag)
            if cancel_flag and cancel_flag.is_set():
                return t, "cancelled"
            if is_duplicate:
                return t, "delete"
            return t, "rename"
        except Exception:
            return t, "error"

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
                    for pending_future in future_to_task:
                        pending_future.cancel()
                    break

                t, action = future.result()
                done += 1
                if progress_callback and total_futures > 0:
                    progress_callback(0.3 + done / total_futures * 0.4)

                if action == "delete":
                    if not dry_run:
                        t["is_duplicate"] = True
                        quarantine_parts = [".SmartSorterPro_Quarantine"]
                        try:
                            quarantine_dir = safe_join_under_root(
                                directory_path, *quarantine_parts
                            )
                            base_name, ext_name = os.path.splitext(t["item_name"])
                            quarantine_name = t["item_name"]
                            quarantine_path = safe_join_under_root(
                                directory_path, *quarantine_parts, quarantine_name
                            )
                            counter = 1
                            while os.path.lexists(quarantine_path):
                                quarantine_name = f"{base_name}_{counter}{ext_name}"
                                quarantine_path = safe_join_under_root(
                                    directory_path, *quarantine_parts, quarantine_name
                                )
                                counter += 1
                        except UnsafePathError as e:
                            error_count += 1
                            logger.error(
                                "Карантин дубликатов заблокирован для '%s': %s",
                                t["item_name"],
                                e,
                            )
                            continue

                        t["dest_final"] = quarantine_path
                        t["dest_dir"] = quarantine_dir
                        t["dest_parts"] = quarantine_parts
                        duplicate_tasks.append(t)
                        if not silent:
                            logger.info(
                                "Дубликат будет перемещен в карантин: %s", t["item_name"]
                            )
                    else:
                        duplicate_count += 1
                        moved_count += 1
                        if not silent:
                            logger.info(
                                "%sБудет перемещен в карантин (дубликат): %s",
                                prefix,
                                t["item_name"],
                            )

                elif action == "rename":
                    base_name, ext_name = os.path.splitext(t["item_name"])
                    counter = 1
                    new_dest = t["dest_final"]
                    while os.path.exists(new_dest):
                        new_name = f"{base_name}_{counter}{ext_name}"
                        new_dest = os.path.join(t["dest_dir"], new_name)
                        counter += 1

                    t["dest_final"] = new_dest
                    ready_to_move.append(t)
                    if counter > 1 and not silent:
                        logger.info(
                            "%sКонфликт имён: '%s' → '%s'",
                            prefix,
                            t["item_name"],
                            os.path.basename(new_dest),
                        )
                elif action == "cancelled":
                    # The worker observed cancellation while fingerprinting.
                    continue
                else:
                    error_count += 1

    # Проверяем отмену после завершения чтения конфликтов. Потоки fingerprint
    # не меняют файлы; при отмене весь неполный план можно безопасно отбросить.
    if cancel_flag and cancel_flag.is_set():
        logger.info("Сортировка отменена до публикации журнала; план отброшен.")
        return moved_count, error_count, skipped_count, duplicate_count

    # Журналируем план до изменений: после сбоя Undo сможет проверить пути.
    if not dry_run and (ready_to_move or duplicate_tasks):
        from .undo import write_sort_log

        log_path = os.path.join(directory_path, "sort_log.json")
        planned_moves = ready_to_move + duplicate_tasks
        log_data = {
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "moves": [
                [
                    os.path.relpath(t["src"], directory_path),
                    os.path.relpath(t["dest_final"], directory_path),
                ]
                for t in planned_moves
            ],
            "version": "4.1",
            "failed": [],
        }
        try:
            write_sort_log(log_path, log_data)
        except Exception as e:
            logger.error(
                "Найден существующий журнал или не удалось его создать. "
                "Сначала выполните Undo; перемещения отменены: %s",
                e,
            )
            return moved_count, error_count + len(planned_moves), skipped_count, duplicate_count

    # Фаза 4: Перемещение файлов с shutil.move
    ready_to_move = ready_to_move + duplicate_tasks
    total_moves = len(ready_to_move)
    for idx, t in enumerate(ready_to_move):
        if cancel_flag and cancel_flag.is_set():
            logger.info("Сортировка отменена пользователем во время перемещения.")
            break

        try:
            if not dry_run:
                destination_name = os.path.basename(t["dest_final"])
                t["dest_dir"] = safe_join_under_root(
                    directory_path, *t["dest_parts"]
                )
                t["dest_final"] = safe_join_under_root(
                    directory_path, *t["dest_parts"], destination_name
                )

                # Создаём папку только после записи журнала, затем повторно
                # проверяем реальный путь перед перемещением файла.
                os.makedirs(t["dest_dir"], exist_ok=True)
                t["dest_dir"] = safe_join_under_root(
                    directory_path, *t["dest_parts"]
                )
                t["dest_final"] = safe_join_under_root(
                    directory_path, *t["dest_parts"], destination_name
                )
                move_file(t["src"], t["dest_final"])

            moved_count += 1
            if t.get("is_duplicate"):
                duplicate_count += 1
            if not silent:
                action_word = "Будет перемещен" if dry_run else "Перемещен"
                logger.info(
                    "%s%s: %s → %s",
                    prefix,
                    action_word,
                    t["item_name"],
                    os.path.relpath(t["dest_final"], directory_path),
                )
        except Exception as e:
            error_count += 1
            logger.error(
                "%sОшибка перемещения '%s': %s", prefix, t["item_name"], e
            )

        if progress_callback and total_moves > 0:
            progress_callback(0.7 + idx / total_moves * 0.3)

    if not silent:
        summary_word = "Анализ завершен" if dry_run else "Сортировка завершена"
        logger.info(
            "%s: %d обработано, %d дубликатов, %d ошибок, %d пропущено",
            summary_word,
            moved_count,
            duplicate_count,
            error_count,
            skipped_count,
        )

    if progress_callback:
        progress_callback(1.0)

    return moved_count, error_count, skipped_count, duplicate_count



def sort_directory(
    directory_path: str,
    silent: bool = False,
    dry_run: bool = False,
    progress_callback=None,
    cancel_flag=None,
) -> tuple[int, int, int, int]:
    """Serialize sorting and analysis against Undo and monitored operations."""
    with filesystem_operation():
        return _sort_directory_unlocked(
            directory_path, silent=silent, dry_run=dry_run,
            progress_callback=progress_callback, cancel_flag=cancel_flag,
        )
