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

from .sorter import move_file

logger = logging.getLogger("SmartSorterPro")


def write_sort_log(log_path: str, log_data: dict) -> None:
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
    tmp_path = log_path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(log_data, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())  # Принудительный сброс на диск
        os.replace(tmp_path, log_path)  # Атомарная замена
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
    undone_count = 0
    errors_count = 0

    logger.info("Начата отмена сортировки. Перемещений для отката: %d", len(moves))

    # Откатываем в обратном порядке
    for src, dest in reversed(moves):
        abs_dest = os.path.join(directory_path, dest) if not os.path.isabs(dest) else dest
        abs_src = os.path.join(directory_path, src) if not os.path.isabs(src) else src

        if not os.path.exists(abs_dest):
            logger.warning("Файл назначения не найден, пропуск: %s", abs_dest)
            errors_count += 1
            continue

        try:
            os.makedirs(os.path.dirname(abs_src), exist_ok=True)
            # Используем move_file вместо os.rename для кросс-дискового отката
            move_file(abs_dest, abs_src)
            undone_count += 1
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

    # Удаляем файл логов
    try:
        os.remove(log_path)
    except Exception:
        pass

    logger.info(
        "Отмена завершена: возвращено файлов %d, ошибок %d",
        undone_count,
        errors_count,
    )
    return undone_count, errors_count
