"""
Откат сортировки и атомарная запись лога операций.

Ключевые возможности:
- Атомарная запись лога через .tmp + os.replace()
- shutil.move для кросс-дискового отката
- Удаление пустых папок после отката
"""

import json
import logging
import os
import tempfile

from .sorter import move_file

logger = logging.getLogger("SmartSorterPro")


def write_sort_log(log_path: str, log_data: dict, *, allow_existing: bool = False) -> None:
    """
    Атомарная запись лога сортировки.

    Использует временный файл + os.replace() для защиты от повреждения
    при падении программы во время записи.

    Args:
        log_path: Путь к файлу лога
        log_data: Данные для записи (словарь)

    Raises:
        OSError: При ошибках записи
        TypeError: При проблемах сериализации JSON
    """
    log_dir = os.path.dirname(os.path.abspath(log_path))
    fd, tmp_path = tempfile.mkstemp(prefix=".sort_log.", suffix=".tmp", dir=log_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(log_data, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())  # Принудительный сброс на диск
        if allow_existing:
            os.replace(tmp_path, log_path)
        else:
            # Публикует новый журнал атомарно и не заменяет уже существующий.
            os.link(tmp_path, log_path)
            os.remove(tmp_path)
        logger.info("Лог сортировки записан: %s", os.path.basename(log_path))
    except Exception:
        # Очищаем временный файл в случае ошибки
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def undo_sorting(directory_path: str) -> tuple[int, int]:
    """
    Откатывает последнюю сортировку по логу sort_log.json.

    Args:
        directory_path: Путь к директории, где находится sort_log.json

    Returns:
        tuple: (undone_count, errors_count)
    """
    log_path = os.path.join(directory_path, "sort_log.json")
    if not os.path.exists(log_path):
        logger.warning("Файл логов сортировки не найден в %s", directory_path)
        return 0, 0

    try:
        with open(log_path, "r", encoding="utf-8") as f:
            log_data = json.load(f)
    except Exception as e:
        logger.error("Не удалось прочитать файл логов: %s", e)
        return 0, 0

    moves = log_data.get("moves", [])
    failures = list(log_data.get("failed", []))
    undone_count = 0
    errors_count = 0

    logger.info("Начата отмена сортировки. Перемещений для отката: %d", len(moves))

    # Откатываем в обратном порядке
    for src, dest in reversed(moves):
        abs_dest = os.path.join(directory_path, dest) if not os.path.isabs(dest) else dest
        abs_src = os.path.join(directory_path, src) if not os.path.isabs(src) else src

        if not os.path.exists(abs_dest):
            # Перемещение могло завершиться перед сбоем, а запись журнала — нет.
            if os.path.exists(abs_src):
                moves.remove([src, dest])
                log_data["moves"] = moves
                log_data["failed"] = failures
                try:
                    write_sort_log(log_path, log_data, allow_existing=True)
                except Exception as e:
                    logger.error("Не удалось обновить журнал отката: %s", e)
                    errors_count += 1
                else:
                    undone_count += 1
                continue
            logger.warning("Файл назначения не найден, пропуск: %s", abs_dest)
            errors_count += 1
            failures.append({"src": src, "dest": dest, "error": "Файл назначения отсутствует"})
            log_data["failed"] = failures
            try:
                write_sort_log(log_path, log_data, allow_existing=True)
            except Exception as e:
                logger.error("Не удалось сохранить ошибку отката: %s", e)
            continue

        try:
            if os.path.exists(abs_src):
                raise FileExistsError(f"Исходный путь уже занят: {abs_src}")
            os.makedirs(os.path.dirname(abs_src), exist_ok=True)
            # Используем move_file вместо os.rename для кросс-дискового отката
            move_file(abs_dest, abs_src)
            undone_count += 1
            moves.remove([src, dest])
            log_data["moves"] = moves
            log_data["failed"] = failures
            write_sort_log(log_path, log_data, allow_existing=True)
            logger.info(
                "Отмена: %s ← %s",
                os.path.basename(abs_src),
                os.path.relpath(abs_dest, directory_path),
            )

            # Удаляем пустые родительские папки
            dir_to_check = os.path.dirname(abs_dest)
            while dir_to_check != directory_path:
                if os.path.exists(dir_to_check) and not os.listdir(dir_to_check):
                    os.rmdir(dir_to_check)
                    logger.debug(
                        "Удалена пустая папка: %s",
                        os.path.relpath(dir_to_check, directory_path),
                    )
                    dir_to_check = os.path.dirname(dir_to_check)
                else:
                    break
        except Exception as e:
            logger.error("Ошибка при возврате файла %s: %s", abs_dest, e)
            errors_count += 1
            failures.append({"src": src, "dest": dest, "error": str(e)})
            log_data["moves"] = moves
            log_data["failed"] = failures
            try:
                write_sort_log(log_path, log_data, allow_existing=True)
            except Exception as log_error:
                logger.error("Не удалось сохранить ошибку отката: %s", log_error)

    # Удаляем журнал только после полного отката.
    if not errors_count and not moves:
        try:
            os.remove(log_path)
        except OSError as e:
            logger.error("Не удалось удалить завершенный журнал: %s", e)

    logger.info(
        "Отмена завершена: возвращено файлов %d, ошибок %d",
        undone_count,
        errors_count,
    )
    return undone_count, errors_count
