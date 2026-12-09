"""Откат сортировки и атомарная запись журнала операций."""

import json
import logging
import ntpath
import os
import tempfile

from .path_utils import validate_path_component, is_reparse_point
from .operation_lock import filesystem_operation

from .sorter import move_file

logger = logging.getLogger("SmartSorterPro")


def write_sort_log(log_path: str, log_data: dict, *, allow_existing: bool = False) -> None:
    """Атомарно публикует журнал; по умолчанию не заменяет существующий."""
    log_dir = os.path.dirname(os.path.abspath(log_path))
    fd, tmp_path = tempfile.mkstemp(prefix=".sort_log.", suffix=".tmp", dir=log_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(log_data, stream, indent=4, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        if allow_existing:
            os.replace(tmp_path, log_path)
        else:
            os.link(tmp_path, log_path)
            os.remove(tmp_path)
        logger.info("Лог сортировки записан: %s", os.path.basename(log_path))
    except Exception:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            logger.exception("Не удалось удалить временный файл журнала: %s", tmp_path)
        raise


def _resolve_journal_path(root: str, relative_path: str) -> str:
    """Проверяет, что путь из журнала остаётся внутри корня, включая symlink."""
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("Путь в журнале должен быть непустой строкой")
    # Журнал создаётся только с относительными путями. Абсолютные пути запрещены.
    if (
        os.path.isabs(relative_path)
        or ntpath.isabs(relative_path)
        or os.path.splitdrive(relative_path)[0]
        or ntpath.splitdrive(relative_path)[0]
    ):
        raise ValueError(f"Абсолютный путь в журнале запрещён: {relative_path}")

    # Reject traversal syntax before normalization, including mixed Windows
    # and POSIX separators. Journal entries are generated as relative paths.
    parts = relative_path.replace("\\", "/").split("/")
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"Недопустимый компонент пути в журнале: {relative_path}")
    for part in parts:
        validate_path_component(part)

    normalized = os.path.join(*parts)
    root_real = os.path.realpath(root)
    candidate = os.path.realpath(os.path.join(root_real, normalized))
    try:
        common = os.path.commonpath([root_real, candidate])
    except ValueError as exc:
        raise ValueError(f"Недопустимый путь в журнале: {relative_path}") from exc
    if os.path.normcase(common) != os.path.normcase(root_real) or os.path.normcase(candidate) == os.path.normcase(root_real):
        raise ValueError(f"Выход за пределы рабочей папки запрещён: {relative_path}")
    return candidate


def _load_journal(log_path: str) -> dict:
    with open(log_path, "r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError("Корень журнала должен быть JSON-объектом")
    moves = data.get("moves")
    failures = data.get("failed", [])
    if not isinstance(moves, list) or not isinstance(failures, list):
        raise ValueError("Поля moves и failed должны быть списками")
    for move in moves:
        if not isinstance(move, list) or len(move) != 2 or not all(isinstance(p, str) for p in move):
            raise ValueError("Каждая операция moves должна содержать два строковых пути")
    data["failed"] = failures
    return data


def _undo_sorting_unlocked(directory_path: str) -> tuple[int, int]:
    """Откатывает журнал, не позволяя ему обращаться за пределы рабочей папки."""
    if is_reparse_point(directory_path):
        logger.error("Корень Undo не должен быть symlink/reparse point: %s", directory_path)
        return 0, 1
    root = os.path.realpath(os.path.abspath(directory_path))
    if not os.path.isdir(root):
        logger.error("Папка для отката не существует: %s", directory_path)
        return 0, 1
    log_path = os.path.join(root, "sort_log.json")
    if is_reparse_point(log_path):
        logger.error("Журнал сортировки не должен быть символической ссылкой: %s", log_path)
        return 0, 1
    if not os.path.isfile(log_path):
        logger.warning("Файл логов сортировки не найден в %s", root)
        return 0, 0

    try:
        log_data = _load_journal(log_path)
        # Проверяем ВЕСЬ журнал до первого перемещения: частичный откат по
        # недоверенному журналу недопустим.
        validated = []
        for src, dest in log_data["moves"]:
            # The sorter only moves files from the selected folder's top level
            # into a category/quarantine subfolder. Restricting this shape
            # prevents a forged journal from targeting arbitrary in-root data
            # such as project files or the journal itself.
            src_parts = src.replace("\\", "/").split("/")
            dest_parts = dest.replace("\\", "/").split("/")
            if len(src_parts) != 1:
                raise ValueError("Исходный путь в журнале должен быть файлом верхнего уровня")
            if len(dest_parts) < 2:
                raise ValueError("Путь назначения должен находиться в подпапке")
            if src_parts[0].casefold() == "sort_log.json" or dest_parts[-1].casefold() == "sort_log.json":
                raise ValueError("Журнал сортировки нельзя перемещать через Undo")

            abs_src = _resolve_journal_path(root, src)
            abs_dest = _resolve_journal_path(root, dest)
            if os.path.normcase(abs_src) == os.path.normcase(abs_dest):
                raise ValueError("Исходный и целевой пути совпадают")
            validated.append((src, dest, abs_src, abs_dest))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
        logger.error("Журнал отката повреждён или содержит небезопасные пути: %s", exc)
        return 0, 1

    moves = list(log_data["moves"])
    failures = list(log_data["failed"])
    undone_count = 0
    errors_count = 0
    journal_dirty = False
    logger.info("Начата отмена сортировки. Перемещений для отката: %d", len(validated))

    for src, dest, abs_src, abs_dest in reversed(validated):
        # Повторно разрешаем пути непосредственно перед операцией: состояние
        # symlink могло измениться после первичной проверки.
        try:
            abs_src = _resolve_journal_path(root, src)
            abs_dest = _resolve_journal_path(root, dest)
            if not os.path.lexists(abs_dest):
                if os.path.lexists(abs_src):
                    moves.remove([src, dest])
                    journal_dirty = True
                    # This entry was only planned; no file moved. Defer the
                    # compacted journal write until the pass ends instead of
                    # rewriting the full JSON document for every untouched file.
                    continue
                raise FileNotFoundError(f"Файл назначения отсутствует: {abs_dest}")
            if os.path.lexists(abs_src):
                raise FileExistsError(f"Исходный путь уже занят: {abs_src}")

            os.makedirs(os.path.dirname(abs_src), exist_ok=True)
            # Проверяем ещё раз после создания каталогов, перед перемещением.
            abs_src = _resolve_journal_path(root, src)
            abs_dest = _resolve_journal_path(root, dest)
            if os.path.lexists(abs_src):
                raise FileExistsError(f"Исходный путь уже занят: {abs_src}")
            move_file(abs_dest, abs_src)
            moves.remove([src, dest])
            log_data["moves"], log_data["failed"] = moves, failures
            write_sort_log(log_path, log_data, allow_existing=True)
            undone_count += 1
            logger.info("Отмена: %s ← %s", os.path.basename(abs_src), os.path.relpath(abs_dest, root))

            dir_to_check = os.path.dirname(abs_dest)
            while dir_to_check != root and os.path.commonpath([root, dir_to_check]) == root:
                if os.path.isdir(dir_to_check) and not os.listdir(dir_to_check):
                    os.rmdir(dir_to_check)
                    dir_to_check = os.path.dirname(dir_to_check)
                else:
                    break
        except Exception as exc:
            logger.error("Ошибка при возврате файла %s: %s", abs_dest, exc)
            errors_count += 1
            failures.append({"src": src, "dest": dest, "error": str(exc)})
            log_data["moves"], log_data["failed"] = moves, failures
            try:
                write_sort_log(log_path, log_data, allow_existing=True)
            except Exception:
                logger.exception("Не удалось сохранить состояние журнала отката")

    if journal_dirty:
        log_data["moves"], log_data["failed"] = moves, failures
        try:
            write_sort_log(log_path, log_data, allow_existing=True)
        except Exception:
            logger.exception("Не удалось сохранить сокращённый журнал отката")
            errors_count += 1

    if not errors_count and not moves:
        try:
            os.remove(log_path)
        except OSError:
            logger.exception("Не удалось удалить завершенный журнал")
            errors_count += 1

    logger.info("Отмена завершена: возвращено файлов %d, ошибок %d", undone_count, errors_count)
    return undone_count, errors_count



def undo_sorting(directory_path: str) -> tuple[int, int]:
    """Serialize Undo against manual and monitored sorting operations."""
    with filesystem_operation():
        return _undo_sorting_unlocked(directory_path)
