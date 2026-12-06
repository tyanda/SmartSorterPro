import os
import sys
import datetime
import logging
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
import hashlib
import time
import json
from concurrent.futures import ThreadPoolExecutor, as_completed

# --- НАСТРОЙКА ЛОГИРОВАНИЯ ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("SmartSorterPro")

# --- 1. НАСТРОЙКИ СОРТИРОВКИ (СИНОНИМЫ И РАСШИРЕНИЯ) ---
FOLDER_ALIASES = {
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
    "Apps": ["Программы"]
}

EXTENSIONS = {
    "AI_Models": ['.safetensors', '.bin', '.ckpt', '.pt'],
    "Torrents": ['.torrent'],
    "Network_Configs": ['.conf', '.ovpn', '.ini'],
    "Adobe_Projects": ['.prproj', '.aep', '.psd', '.psb', '.ai', '.sesx', '.epr'],
    "Vector_Graphic": ['.eps', '.svg', '.cdr', '.indd', '.idml', '.pdf'],
    "Design_Fonts": ['.ttf', '.otf', '.woff', '.woff2', '.eot'],
    "3D_Models": ['.obj', '.fbx', '.max', '.c4d', '.blend', '.stl', '.3ds', '.exr', '.hdr'],
    "Photos_RAW": ['.raw', '.cr2', '.cr3', '.nef', '.arw', '.dng', '.tiff', '.tif', '.heic'],
    "Images_Web": ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.ico'],
    "Video_Source": ['.mp4', '.mov', '.mkv', '.avi', '.m4v', '.flv', '.webm', '.prores', '.mxf', '.srt', '.vtt'],
    "Audio_Pro": ['.wav', '.flac', '.mp3', '.m4a', '.ogg', '.cue', '.flp', '.mid', '.midi', '.sf2'],
    "Docs": ['.txt', '.doc', '.docx', '.xls', '.xlsx', '.csv', '.rtf', '.json', '.xml'],
    "Archives": ['.zip', '.rar', '.7z', '.tar', '.gz', '.iso', '.img'],
    "Apps": ['.exe', '.msi', '.cmd', '.vbs', '.bat']
}

DATE_SORT_CATEGORIES = ["Audio_Pro", "Video_Source", "Photos_RAW", "Images_Web"]

NAME_PATTERNS = {
    "Images_Web": ["screenshot", "скриншот", "snip"],
    "Docs": ["report", "отчет", "invoice", "счет", "договор"]
}

def get_target_folder(base_path, category):
    """
    Определяет имя целевой папки для категории.
    Приоритет: существующая папка-синоним > имя категории.
    """
    if category in FOLDER_ALIASES:
        for alias in FOLDER_ALIASES[category]:
            alias_path = os.path.join(base_path, alias)
            if os.path.isdir(alias_path):
                return alias
    return category

def get_self_filenames():
    """Возвращает список возможных имен запускаемого скрипта/exe и служебных файлов для защиты от перемещения"""
    names = ["SmartSorterPro.exe", "SmartSorterPro.py", "sort_log.json"]
    try:
        if "__file__" in globals():
            names.append(os.path.basename(__file__))
    except Exception:
        pass
    try:
        if sys.executable:
            names.append(os.path.basename(sys.executable))
    except Exception:
        pass
    return list(set(names))

def get_photo_date(file_path):
    """Пытается получить оригинальную дату создания фото из EXIF метаданных"""
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS
        with Image.open(file_path) as img:
            exif = img.getexif()
            if exif:
                # Проверяем основной словарь тегов
                for tag, value in exif.items():
                    decoded_tag = TAGS.get(tag, tag)
                    if decoded_tag in ("DateTime", "DateTimeOriginal"):
                        if value and isinstance(value, str) and len(value) >= 7:
                            return value[:7].replace(":", "-")
                # Проверяем Exif SubIFD (тег 0x8769)
                try:
                    exif_data = exif.get_ifd(0x8769)
                    if exif_data:
                        dt_orig = exif_data.get(36867) # 36867 = DateTimeOriginal
                        if dt_orig and isinstance(dt_orig, str) and len(dt_orig) >= 7:
                            return dt_orig[:7].replace(":", "-")
                except Exception:
                    pass
    except Exception:
        pass
    return None

def calculate_md5(file_path):
    """Вычисляет MD5-хеш файла"""
    hash_md5 = hashlib.md5()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception:
        return None

def is_file_locked(file_path):
    """Проверяет, занят ли файл другим процессом (например, скачивается или копируется)"""
    # 1. Проверяем изменение размера за 100мс
    try:
        size1 = os.path.getsize(file_path)
        time.sleep(0.1)
        size2 = os.path.getsize(file_path)
        if size1 != size2:
            return True
    except OSError:
        return True

    # 2. Проверяем эксклюзивный доступ к файлу
    try:
        with open(file_path, 'rb'):
            pass
        return False
    except (PermissionError, OSError):
        return True

def undo_sorting(directory_path):
    """Откатывает последнюю сортировку по логу sort_log.json"""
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
        # Если пути относительные, делаем их абсолютными
        abs_dest = os.path.join(directory_path, dest) if not os.path.isabs(dest) else dest
        abs_src = os.path.join(directory_path, src) if not os.path.isabs(src) else src

        if not os.path.exists(abs_dest):
            logger.warning("Файл назначения не найден, пропуск: %s", abs_dest)
            errors_count += 1
            continue

        try:
            os.makedirs(os.path.dirname(abs_src), exist_ok=True)
            os.rename(abs_dest, abs_src)
            undone_count += 1
            logger.info("Отмена: %s ← %s", os.path.basename(abs_src), os.path.relpath(abs_dest, directory_path))

            # Удаляем пустые родительские папки
            dir_to_check = os.path.dirname(abs_dest)
            while dir_to_check != directory_path:
                if os.path.exists(dir_to_check) and not os.listdir(dir_to_check):
                    os.rmdir(dir_to_check)
                    logger.debug("Удалена пустая папка: %s", os.path.relpath(dir_to_check, directory_path))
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

    logger.info("Отмена завершена: возвращено файлов %d, ошибок %d", undone_count, errors_count)
    return undone_count, errors_count

def sort_directory(directory_path, silent=False, dry_run=False, progress_callback=None):
    if not directory_path or not os.path.exists(directory_path):
        return 0, 0, 0

    moved_count = 0
    error_count = 0
    skipped_count = 0
    moves_made = []

    # Игнорируем системный мусор
    IGNORE_FILES = {'.DS_Store', 'Thumbs.db', 'desktop.ini'}

    try:
        items = [f for f in os.listdir(directory_path)
                 if os.path.isfile(os.path.join(directory_path, f))]
    except PermissionError as e:
        logger.error("Нет прав на чтение папки %s: %s", directory_path, e)
        return 0, 0, 0
    except OSError as e:
        logger.error("Ошибка при чтении папки %s: %s", directory_path, e)
        return 0, 0, 0

    total = len(items)
    prefix = "[АНАЛИЗ] " if dry_run else ""
    self_names = get_self_filenames()

    # 1. Сначала собираем все задачи на перемещение
    move_tasks = []

    for idx, item in enumerate(items):
        if item in IGNORE_FILES or item in self_names:
            continue

        item_path = os.path.join(directory_path, item)

        if not dry_run and is_file_locked(item_path):
            if not silent:
                logger.info("Файл занят, пропускаем: %s", item)
            skipped_count += 1
            continue

        target_category = None
        item_lower = item.lower()

        # Приоритет 1: по маске имени
        for category, patterns in NAME_PATTERNS.items():
            if any(p.lower() in item_lower for p in patterns):
                target_category = category
                break

        # Приоритет 2: по расширению
        if not target_category:
            _, ext = os.path.splitext(item)
            for category, exts in EXTENSIONS.items():
                if ext.lower() in exts:
                    target_category = category
                    break

        # Определяем финальный путь
        if target_category:
            main_folder_name = get_target_folder(directory_path, target_category)
            dest_path = os.path.join(directory_path, main_folder_name)

            if target_category in DATE_SORT_CATEGORIES:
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

        # Апдейт прогресс-бара раз в 20 файлов
        if progress_callback and idx % 20 == 0 and total > 0:
            progress_callback(idx / total * 0.3) # 30% на фазу анализа

    # 2. Группируем по конфликтам имён для батчевой проверки MD5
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

    # 3. Параллельно считаем MD5 только там где размеры совпадают
    def check_duplicate(t):
        src = t['src']
        dest = t['dest_final']
        try:
            if os.path.getsize(src) != os.path.getsize(dest):
                return t, 'rename' # размеры разные = не дубликат

            # Размеры одинаковые, считаем MD5
            src_hash = calculate_md5(src)
            dest_hash = calculate_md5(dest)
            if src_hash and dest_hash and src_hash == dest_hash:
                return t, 'delete' # дубликат
            else:
                return t, 'rename' # хеши разные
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
                t, action = future.result()
                done += 1
                if progress_callback and total_futures > 0:
                    progress_callback(0.3 + done / total_futures * 0.4) # 40% на MD5

                if action == 'delete':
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
                    # Генерируем новое имя с суффиксом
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

    # 4. Перемещаем все готовые файлы
    total_moves = len(ready_to_move)
    for idx, t in enumerate(ready_to_move):
        try:
            if not dry_run:
                # [DEBUG] Проверка на кросс-дисковое перемещение
                src_drive = os.path.splitdrive(t['src'])[0]
                dest_drive = os.path.splitdrive(t['dest_final'])[0]
                if src_drive != dest_drive:
                    logger.warning("[ДЕБАГ] КРОСС-ДИСКОВОЕ ПЕРЕМЕЩЕНИЕ: %s (%s) → %s (%s)",
                                   t['item_name'], src_drive, os.path.relpath(t['dest_final'], directory_path), dest_drive)
                else:
                    logger.debug("[ДЕБАГ] Обычное перемещение (один диск %s): %s", src_drive, t['item_name'])

                os.rename(t['src'], t['dest_final'])
                moves_made.append([
                    os.path.relpath(t['src'], directory_path),
                    os.path.relpath(t['dest_final'], directory_path)
                ])

            moved_count += 1
            if not silent:
                action_word = "Будет перемещен" if dry_run else "Перемещен"
                logger.info("%s%s: %s → %s", prefix, action_word,
                            t['item_name'], os.path.relpath(t['dest_final'], directory_path))
        except FileExistsError:
            error_count += 1
            logger.error("[ДЕБАГ] FileExistsError: файл '%s' уже существует в '%s' (race condition!)",
                         t['item_name'], os.path.relpath(t['dest_dir'], directory_path))
        except OSError as e:
            error_count += 1
            # [DEBUG] Проверяем, связана ли ошибка с разными дисками
            if hasattr(e, 'winerror') and e.winerror == 17:
                logger.error("[ДЕБАГ] OSError winerror=17 (кросс-дисковое перемещение?): '%s' → '%s': %s",
                             t['item_name'], os.path.relpath(t['dest_final'], directory_path), e)
            else:
                logger.error("[ДЕБАГ] OSError при перемещении '%s': winerror=%s, %s",
                             t['item_name'], getattr(e, 'winerror', 'N/A'), e)
        except Exception as e:
            error_count += 1
            logger.error("%sОшибка перемещения '%s': %s", prefix, t['item_name'], e)

        if progress_callback and total_moves > 0:
            progress_callback(0.7 + idx / total_moves * 0.3) # 30% на перемещение

    # 5. Пишем лог для отката
    if moves_made and not dry_run:
        log_path = os.path.join(directory_path, "sort_log.json")
        log_data = {
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "moves": moves_made
        }
        try:
            with open(log_path, "w", encoding="utf-8") as f:
                json.dump(log_data, f, indent=4, ensure_ascii=False)
            logger.info("Лог сортировки записан: sort_log.json")
        except Exception as e:
            logger.error("Ошибка записи sort_log.json: %s", e)

    if not silent:
        summary_word = "Анализ завершен" if dry_run else "Сортировка завершена"
        logger.info("%s: %d обработано, %d ошибок, %d пропущено",
            summary_word, moved_count, error_count, skipped_count
        )

    if progress_callback:
        progress_callback(1.0)

    return moved_count, error_count, skipped_count

# --- 2. ИНТЕРФЕЙС ПРИЛОЖЕНИЯ (GUI) ---

class TextHandler(logging.Handler):
    """Кастомный обработчик для перенаправления логов в CTkTextbox"""
    def __init__(self, textbox):
        super().__init__()
        self.textbox = textbox

    def emit(self, record):
        msg = self.format(record)
        # Безопасное обновление GUI из фоновых потоков через after
        self.textbox.after(0, self.append_log, msg)

    def append_log(self, msg):
        # Проверяем, существует ли ещё виджет (окно не закрыто)
        if not self.textbox.winfo_exists():
            return
        try:
            self.textbox.configure(state="normal")
            self.textbox.insert("end", msg + "\n")
            self.textbox.see("end")
            self.textbox.configure(state="disabled")
        except tk.TclError:
            # Виджет был уничтожен — игнорируем
            pass

# Настройка темы CustomTkinter
ctk.set_appearance_mode("System")  # Системная тема по умолчанию
ctk.set_default_color_theme("blue")  # Синяя цветовая тема

class SmartSorterApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Smart Pro Sorter v2.1")
        self.geometry("700x520")
        self.resizable(True, True)
        self.minsize(650, 480)

        # Состояния
        self.is_monitoring = False
        self.monitor_job = None
        self.sorting_in_progress = False

        # Сетка главного окна
        self.grid_rowconfigure(5, weight=1)  # Текстовое поле растягивается
        self.grid_columnconfigure(0, weight=1)

        # --- ЗАГОЛОВОК И ВЫБОР ТЕМЫ ---
        self.frame_header = ctk.CTkFrame(self, fg_color="transparent")
        self.frame_header.grid(row=0, column=0, padx=20, pady=(15, 10), sticky="ew")
        self.frame_header.grid_columnconfigure(0, weight=1)

        self.label_title = ctk.CTkLabel(
            self.frame_header,
            text="Smart Pro Sorter v2.1",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold")
        )
        self.label_title.grid(row=0, column=0, sticky="w")

        self.theme_label = ctk.CTkLabel(self.frame_header, text="Оформление:")
        self.theme_label.grid(row=0, column=1, padx=(10, 5), sticky="e")

        self.theme_option = ctk.CTkOptionMenu(
            self.frame_header,
            values=["System", "Dark", "Light"],
            command=self.change_theme,
            width=100
        )
        self.theme_option.grid(row=0, column=2, sticky="e")
        self.theme_option.set("System")

        # --- ВВОД ПУТИ ---
        self.frame_path = ctk.CTkFrame(self)
        self.frame_path.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        self.frame_path.grid_columnconfigure(0, weight=1)

        self.label_path = ctk.CTkLabel(
            self.frame_path,
            text="Путь к папке для автоматической очистки:",
            font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.label_path.grid(row=0, column=0, padx=15, pady=(10, 2), sticky="w")

        self.entry_path = ctk.CTkEntry(
            self.frame_path,
            placeholder_text="Выберите папку..."
        )
        self.entry_path.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="ew")

        self.btn_browse = ctk.CTkButton(
            self.frame_path,
            text="Обзор...",
            width=100,
            command=self.select_folder
        )
        self.btn_browse.grid(row=1, column=1, padx=(0, 15), pady=(0, 15), sticky="e")

        # --- УПРАВЛЯЮЩИЕ КНОПКИ ---
        self.frame_controls = ctk.CTkFrame(self, fg_color="transparent")
        self.frame_controls.grid(row=2, column=0, padx=20, pady=10, sticky="ew")
        self.frame_controls.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.btn_analyze = ctk.CTkButton(
            self.frame_controls,
            text="Анализ (Тест)",
            fg_color="#e67e22",
            hover_color="#d35400",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.start_analysis_thread,
            height=38
        )
        self.btn_analyze.grid(row=0, column=0, padx=(0, 4), sticky="ew")

        self.btn_start = ctk.CTkButton(
            self.frame_controls,
            text="Навести порядок",
            fg_color="#2ecc71",
            hover_color="#27ae60",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.start_sorting_thread,
            height=38
        )
        self.btn_start.grid(row=0, column=1, padx=4, sticky="ew")

        self.btn_undo = ctk.CTkButton(
            self.frame_controls,
            text="Отменить",
            fg_color="#7f8c8d",
            hover_color="#95a5a6",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.start_undo_thread,
            height=38
        )
        self.btn_undo.grid(row=0, column=2, padx=4, sticky="ew")

        self.btn_monitor = ctk.CTkButton(
            self.frame_controls,
            text="Включить авто-слежение",
            fg_color="#3498db",
            hover_color="#2980b9",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.toggle_monitoring,
            height=38
        )
        self.btn_monitor.grid(row=0, column=3, padx=(4, 0), sticky="ew")

        # --- ПРОГРЕСС-БАР ---
        self.progress_bar = ctk.CTkProgressBar(self, height=8)
        self.progress_bar.grid(row=3, column=0, padx=20, pady=10, sticky="ew")
        self.progress_bar.set(0.0)

        # --- КОНСОЛЬ ЛОГОВ ---
        self.label_console = ctk.CTkLabel(
            self,
            text="Логи и события системы:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold")
        )
        self.label_console.grid(row=4, column=0, padx=20, pady=(10, 2), sticky="w")

        self.textbox_logs = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(family="Consolas", size=11),
            state="disabled",
            wrap="word"
        )
        self.textbox_logs.grid(row=5, column=0, padx=20, pady=(0, 20), sticky="nsew")

        # Подключение логгера к GUI
        self.setup_logging()
        logger.info("Приложение запущено и готово к работе.")

    def change_theme(self, new_theme):
        ctk.set_appearance_mode(new_theme)

    def setup_logging(self):
        self.log_handler = TextHandler(self.textbox_logs)
        self.log_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
        logger.addHandler(self.log_handler)

    def select_folder(self):
        folder_selected = filedialog.askdirectory()
        if folder_selected:
            self.entry_path.delete(0, tk.END)
            self.entry_path.insert(0, folder_selected)
            logger.info("Выбрана рабочая директория: %s", folder_selected)

    def set_gui_state(self, state):
        """Включение/выключение элементов управления во время работы"""
        self.entry_path.configure(state=state)
        self.btn_browse.configure(state=state)
        self.btn_analyze.configure(state=state)
        self.btn_start.configure(state=state)
        self.btn_undo.configure(state=state)

        # Кнопка авто-мониторинга имеет независимое поведение
        if state == "disabled":
            self.btn_monitor.configure(state="disabled")
        else:
            self.btn_monitor.configure(state="normal")

    def start_sorting_thread(self):
        path = self.entry_path.get()
        if not path or not os.path.exists(path):
            messagebox.showwarning("Внимание", "Пожалуйста, выберите корректную папку!")
            return

        # [DEBUG] Проверка на повторный запуск
        if self.sorting_in_progress:
            logger.warning("[ДЕБАГ] ПОПЫТКА ЗАПУСКА СОРТИРОВКИ, КОГДА sorting_in_progress=%s", self.sorting_in_progress)
            messagebox.showwarning("Внимание", "Сортировка уже выполняется! Дождитесь завершения.")
            return
        logger.info("[ДЕБАГ] start_sorting_thread: sorting_in_progress установлен в True, путь=%s", path)

        self.sorting_in_progress = True
        self.set_gui_state("disabled")
        self.progress_bar.configure(mode="determinate") # используем determinate для реального прогресса
        self.progress_bar.set(0.0)

        # Запускаем сортировку в фоне
        threading.Thread(target=self.run_sorting, args=(path, False), daemon=True).start()

    def start_analysis_thread(self):
        path = self.entry_path.get()
        if not path or not os.path.exists(path):
            messagebox.showwarning("Внимание", "Пожалуйста, выберите корректную папку для анализа!")
            return

        # [DEBUG] Проверка на повторный запуск
        if self.sorting_in_progress:
            logger.warning("[ДЕБАГ] ПОПЫТКА ЗАПУСКА АНАЛИЗА, КОГДА sorting_in_progress=%s", self.sorting_in_progress)
            messagebox.showwarning("Внимание", "Анализ уже выполняется! Дождитесь завершения.")
            return
        logger.info("[ДЕБАГ] start_analysis_thread: sorting_in_progress установлен в True, путь=%s", path)

        self.sorting_in_progress = True
        self.set_gui_state("disabled")
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)

        # Запускаем анализ в фоне (dry_run=True)
        threading.Thread(target=self.run_sorting, args=(path, True), daemon=True).start()

    def run_sorting(self, path, dry_run):
        try:
            def update_progress(val):
                self.after(0, self.progress_bar.set, val)

            moved, errors, skipped = sort_directory(path, silent=False, dry_run=dry_run, progress_callback=update_progress)
            # Обновление UI выполняем в основном потоке через after
            self.after(0, self.sorting_done, moved, errors, skipped, dry_run)
        except Exception as e:
            logger.error("Критическая ошибка при обработке: %s", e)
            self.after(0, self.sorting_done, 0, 1, 0, dry_run)

    def sorting_done(self, moved, errors, skipped, dry_run):
        logger.info("[ДЕБАГ] sorting_done: sorting_in_progress сброшен в False (moved=%d, errors=%d, skipped=%d, dry_run=%s)",
                     moved, errors, skipped, dry_run)
        self.sorting_in_progress = False
        self.progress_bar.set(1.0)
        self.set_gui_state("normal")

        if dry_run:
            messagebox.showinfo(
                "Анализ завершен",
                f"Результаты предварительного анализа:\n\n"
                f"Будет перемещено файлов: {moved}\n"
                f"Пропущено: {skipped}\n"
                f"Ошибок моделирования: {errors}\n\n"
                f"Детали смотрите в консоли событий."
            )
        else:
            if errors > 0:
                messagebox.showwarning(
                    "Сортировка с ошибками",
                    f"Перемещено: {moved}\n"
                    f"Ошибок: {errors}\n"
                    f"Пропущено: {skipped}\n\n"
                    f"Подробности записаны в лог-консоль."
                )
            elif moved > 0:
                messagebox.showinfo(
                    "Успех",
                    f"Сортировка завершена!\n"
                    f"Перемещено файлов: {moved}\n"
                    f"Пропущено (нет категории): {skipped}"
                )
            else:
                messagebox.showinfo("Результат", "В папке уже идеальный порядок!")

    def start_undo_thread(self):
        path = self.entry_path.get()
        if not path or not os.path.exists(path):
            messagebox.showwarning("Внимание", "Пожалуйста, выберите корректную папку!")
            return

        log_path = os.path.join(path, "sort_log.json")
        if not os.path.exists(log_path):
            messagebox.showinfo("Инфо", "История сортировки (sort_log.json) не найдена. Откат невозможен.")
            return

        if not messagebox.askyesno("Подтверждение отката", "Вы действительно хотите вернуть файлы на свои места?"):
            return

        self.sorting_in_progress = True
        self.set_gui_state("disabled")
        self.progress_bar.configure(mode="indeterminate")
        self.progress_bar.start()

        # Запускаем откат в фоне
        threading.Thread(target=self.run_undo, args=(path,), daemon=True).start()

    def run_undo(self, path):
        try:
            undone, errors = undo_sorting(path)
            self.after(0, self.undo_done, undone, errors)
        except Exception as e:
            logger.error("Критическая ошибка при отмене сортировки: %s", e)
            self.after(0, self.undo_done, 0, 1)

    def undo_done(self, undone, errors):
        logger.info("[ДЕБАГ] undo_done: sorting_in_progress сброшен в False (undone=%d, errors=%d)", undone, errors)
        self.sorting_in_progress = False
        self.progress_bar.stop()
        self.progress_bar.set(0.0)
        self.set_gui_state("normal")

        if errors > 0:
            messagebox.showwarning(
                "Откат завершен с ошибками",
                f"Успешно возвращено файлов: {undone}\n"
                f"Ошибок перемещения: {errors}\n\n"
                f"Детали смотрите в консоли событий."
            )
        elif undone > 0:
            messagebox.showinfo(
                "Успех",
                f"Откат сортировки успешно завершен!\n"
                f"Возвращено файлов на исходные места: {undone}"
            )
        else:
            messagebox.showinfo("Результат", "Файлы для отмены не найдены.")

    def toggle_monitoring(self):
        """Включение и выключение фонового отслеживания папки"""
        path = self.entry_path.get()

        if not path or not os.path.exists(path):
            messagebox.showwarning("Внимание", "Выберите корректную папку для отслеживания!")
            return

        if not self.is_monitoring:
            # Включаем режим слежения
            self.is_monitoring = True
            logger.info("Запущено автоматическое слежение за папкой: %s", path)

            # Меняем стиль кнопки на Стоп
            self.btn_monitor.configure(
                text="Стоп слежение",
                fg_color="#e74c3c",
                hover_color="#c0392b"
            )

            # Отключаем ручной запуск, отмену и выбор папки
            self.entry_path.configure(state="disabled")
            self.btn_browse.configure(state="disabled")
            self.btn_analyze.configure(state="disabled")
            self.btn_start.configure(state="disabled")
            self.btn_undo.configure(state="disabled")

            self.run_monitoring_loop()
        else:
            # Выключаем режим слежения
            self.is_monitoring = False
            if self.monitor_job:
                self.after_cancel(self.monitor_job)
                self.monitor_job = None

            logger.info("Автоматическое слежение остановлено.")

            # Возвращаем стиль кнопки
            self.btn_monitor.configure(
                text="Включить авто-слежение",
                fg_color="#3498db",
                hover_color="#2980b9"
            )

            # Включаем элементы интерфейса
            self.entry_path.configure(state="normal")
            self.btn_browse.configure(state="normal")
            self.btn_analyze.configure(state="normal")
            self.btn_start.configure(state="normal")
            self.btn_undo.configure(state="normal")

    def run_monitoring_loop(self):
        """Фоновый цикл проверки папки раз в 5 секунд"""
        if self.is_monitoring:
            path = self.entry_path.get()

            # Запускаем проверку в отдельном потоке, чтобы GUI не замерзал во время работы авто-слежения
            threading.Thread(target=self._run_monitoring_sort, args=(path,), daemon=True).start()

            # Повторяем через 5 секунд
            self.monitor_job = self.after(5000, self.run_monitoring_loop)

    def _run_monitoring_sort(self, path):
        try:
            # [DEBUG] Проверка пересечения с ручной сортировкой
            if self.sorting_in_progress:
                logger.warning("[ДЕБАГ] АВТО-СЛЕЖЕНИЕ ПРОПУЩЕНО: sorting_in_progress=%s", self.sorting_in_progress)
                return
            logger.info("[ДЕБАГ] АВТО-СЛЕЖЕНИЕ: запуск sort_directory для %s", path)
            # В режиме авто-слежения запускаем без лишних диалоговых окон
            sort_directory(path, silent=True, dry_run=False)
        except Exception as e:
            logger.error("Ошибка в цикле авто-слежения: %s", e)

if __name__ == "__main__":
    app = SmartSorterApp()
    app.mainloop()
