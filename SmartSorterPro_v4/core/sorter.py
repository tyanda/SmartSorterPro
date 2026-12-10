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
    """Build the shared immutable plan, then optionally execute it safely."""
    from .sort_plan import _build_sort_plan_unlocked

    planning_progress = (
        (lambda value: progress_callback(value * 0.7))
        if progress_callback else None
    )
    plan = _build_sort_plan_unlocked(
        directory_path,
        cancel_flag=cancel_flag,
        progress_callback=planning_progress,
        log_prefix="[АНАЛИЗ] " if dry_run else "",
        silent=silent,
    )
    if plan.status == "cancelled":
        logger.info("Планирование отменено; неполный план не будет исполнен.")
        return 0, 0, 0, 0

    preview_moved_count = plan.summary.moved
    error_count = plan.summary.errors
    skipped_count = plan.summary.skipped
    preview_duplicate_count = plan.summary.quarantined
    prefix = "[АНАЛИЗ] " if dry_run else ""

    if plan.status == "failed":
        return preview_moved_count, error_count, skipped_count, preview_duplicate_count

    if dry_run:
        if not silent:
            logger.info(
                "Анализ завершен: %d обработано, %d дубликатов, %d ошибок, %d пропущено",
                preview_moved_count, preview_duplicate_count, error_count, skipped_count,
            )
        if progress_callback:
            progress_callback(1.0)
        return preview_moved_count, error_count, skipped_count, preview_duplicate_count

    if cancel_flag is not None and cancel_flag.is_set():
        logger.info("Сортировка отменена до публикации журнала; план отброшен.")
        return 0, 0, skipped_count, 0

    root = os.path.abspath(directory_path)
    planned = []
    for row in plan.rows:
        if row.outcome not in {"planned", "quarantine"}:
            continue
        try:
            # Snapshot identity prevents a replacement file from being moved
            # merely because it reused the same top-level filename.
            current = os.stat(row.source_path, follow_symlinks=False)
            identity = (
                current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns
            )
            if (
                is_reparse_point(row.source_path, current)
                or not stat.S_ISREG(current.st_mode)
                or identity != row.source_identity
            ):
                raise OSError("Исходный файл изменился после построения плана")

            parts = tuple(row.destination_parts)
            if not parts:
                raise UnsafePathError("В плане отсутствуют компоненты назначения")
            destination_name = os.path.basename(row.destination_path)
            destination_dir = safe_join_under_root(root, *parts)
            destination = safe_join_under_root(root, *parts, destination_name)

            if row.outcome == "quarantine" and os.path.lexists(destination):
                base_name, ext_name = os.path.splitext(row.source_name)
                counter = 1
                while os.path.lexists(destination):
                    destination_name = f"{base_name}_{counter}{ext_name}"
                    destination = safe_join_under_root(root, *parts, destination_name)
                    counter += 1
            elif os.path.lexists(destination):
                raise FileExistsError(
                    f"Назначение появилось после анализа: {destination}"
                )

            planned.append({
                "src": row.source_path,
                "dest_dir": destination_dir,
                "dest_final": destination,
                "dest_parts": parts,
                "item_name": row.source_name,
                "is_duplicate": row.is_duplicate,
                "identity": row.source_identity,
            })
        except Exception as exc:
            error_count += 1
            logger.error("План для '%s' устарел или небезопасен: %s", row.source_name, exc)

    if cancel_flag is not None and cancel_flag.is_set():
        logger.info("Сортировка отменена до публикации журнала; план отброшен.")
        return 0, error_count, skipped_count, 0

    if planned:
        from .undo import write_sort_log

        log_path = os.path.join(root, "sort_log.json")
        log_data = {
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "moves": [
                [
                    os.path.relpath(task["src"], root),
                    os.path.relpath(task["dest_final"], root),
                ]
                for task in planned
            ],
            "version": "4.1",
            "failed": [],
        }
        try:
            # Journal publication remains before directory creation or moves.
            write_sort_log(log_path, log_data)
        except Exception as exc:
            logger.error(
                "Найден существующий журнал или не удалось его создать. "
                "Сначала выполните Undo; перемещения отменены: %s", exc,
            )
            return 0, error_count + len(planned), skipped_count, 0

    moved_count = 0
    duplicate_count = 0
    total_moves = len(planned)
    for index, task in enumerate(planned):
        if cancel_flag is not None and cancel_flag.is_set():
            logger.info("Сортировка отменена пользователем во время перемещения.")
            break
        try:
            current = os.stat(task["src"], follow_symlinks=False)
            identity = (
                current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns
            )
            if (
                is_reparse_point(task["src"], current)
                or not stat.S_ISREG(current.st_mode)
                or identity != task["identity"]
            ):
                raise OSError("Исходный файл изменился перед перемещением")

            parts = task["dest_parts"]
            destination_name = os.path.basename(task["dest_final"])
            destination_dir = safe_join_under_root(root, *parts)
            destination = safe_join_under_root(root, *parts, destination_name)
            if os.path.lexists(destination):
                raise FileExistsError(f"Файл назначения уже существует: {destination}")

            os.makedirs(destination_dir, exist_ok=True)
            # Resolve again after mkdir to reject a concurrently introduced
            # symlink/junction/reparse point before handing the path to move_file.
            destination_dir = safe_join_under_root(root, *parts)
            destination = safe_join_under_root(root, *parts, destination_name)
            if os.path.lexists(destination):
                raise FileExistsError(f"Файл назначения уже существует: {destination}")
            move_file(task["src"], destination)

            moved_count += 1
            if task["is_duplicate"]:
                duplicate_count += 1
            if not silent:
                logger.info(
                    "%sПеремещен: %s → %s",
                    prefix, task["item_name"], os.path.relpath(destination, root),
                )
        except Exception as exc:
            error_count += 1
            logger.error("Ошибка перемещения '%s': %s", task["item_name"], exc)

        if progress_callback and total_moves:
            progress_callback(0.7 + (index + 1) / total_moves * 0.3)

    if not silent:
        logger.info(
            "Сортировка завершена: %d обработано, %d дубликатов, %d ошибок, %d пропущено",
            moved_count, duplicate_count, error_count, skipped_count,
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
