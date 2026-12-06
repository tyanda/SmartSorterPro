# План рефакторинга SmartSorterPro v3

## Общая архитектура

```
SmartSorterPro_v3/
├── main.py                    # Точка входа
├── config.json                # Пользовательские настройки (категории, темы)
├── core/
│   ├── __init__.py
│   ├── sorter.py              # Логика сортировки (shutil.move, MD5→SHA256 fingerprint)
│   ├── hasher.py              # Умное хеширование (размер → частичный → полный)
│   ├── undo.py                # Откат сортировки (атомарная запись лога)
│   └── config_loader.py       # Загрузка config.json
├── gui/
│   ├── __init__.py
│   ├── app.py                 # Главное окно (CTk)
│   ├── theme_manager.py       # Темы: System, Dark, Light, Blue Neon, Graphite, Cyber
│   ├── stats_widget.py        # Блок статистики (файлы, дубликаты, скорость)
│   ├── log_table.py           # Таблица операций вместо текстового лога
│   └── drag_drop.py           # Drag & Drop папок
├── monitoring/
│   ├── __init__.py
│   ├── poll_monitor.py        # Старый polling-монитор (запасной)
│   └── watchdog_monitor.py    # Новый watchdog-монитор (основной)
├── ai/
│   ├── __init__.py
│   └── classifier.py          # ИИ-классификация (будущая версия)
└── requirements.txt           # Зависимости
```

---

## Этап 1: Критические баги (P0)

### 1.1. `os.rename` → `shutil.move` для кросс-дискового перемещения

**Файлы:** `core/sorter.py`

**Проблема:** `os.rename()` не работает между разными дисками (C: → D:).

**Решение:**

```python
import shutil

def move_file(src: str, dest: str) -> None:
    try:
        os.rename(src, dest)
    except OSError:
        shutil.move(src, dest)
```

Применить также в `undo.py` для отката.

---

### 1.2. Умное хеширование (SHA256 fingerprint)

**Файлы:** `core/hasher.py`

**Проблема:** MD5 всего файла для 100 ГБ — недопустимо долго.

**Решение — многоуровневый fingerprint:**

```python
def get_file_fingerprint(file_path: str) -> dict:
    """Быстрый fingerprint файла для дедупликации."""
    stat = os.stat(file_path)
    size = stat.st_size

    # Уровень 1: размер (мгновенно)
    fingerprint = {"size": size}

    # Уровень 2: первые 1 МБ + последние 1 МБ (быстро)
    sample_size = 1024 * 1024  # 1 МБ
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        head = f.read(sample_size)
        sha.update(head)
        if size > sample_size * 2:
            f.seek(-sample_size, os.SEEK_END)
            tail = f.read(sample_size)
            sha.update(tail)
    fingerprint["partial_hash"] = sha.hexdigest()

    # Уровень 3: полный хеш (только если partial совпал)
    # Вычисляется отдельно по запросу
    return fingerprint

def compute_full_hash(file_path: str) -> str:
    """Полный SHA256 файла (тяжёлая операция)."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha.update(chunk)
    return sha.hexdigest()
```

**Логика дедупликации:**

1. Сравнить размеры → если разные → не дубликат
2. Сравнить partial_hash → если разные → не дубликат
3. Только если размер И partial_hash совпали → считать полный SHA256

---

### 1.3. Защита от гонок в авто-слежении

**Файлы:** `monitoring/watchdog_monitor.py`, `core/sorter.py`

**Проблема:** `threading.Thread(...)` каждые 5 секунд может создать множество потоков, если сортировка занимает >5 секунд.

**Решение:**

```python
class SortManager:
    def __init__(self):
        self._sorting_lock = threading.Lock()
        self._sorting_in_progress = False

    def try_start_sort(self, path: str) -> bool:
        if not self._sorting_lock.acquire(blocking=False):
            logger.warning("Сортировка уже выполняется, пропускаем")
            return False
        try:
            self._sorting_in_progress = True
            self._do_sort(path)
        finally:
            self._sorting_in_progress = False
            self._sorting_lock.release()
```

Использовать `threading.Lock()` с `blocking=False` вместо простого флага.

---

### 1.4. Атомарная запись лога

**Файлы:** `core/undo.py`

**Проблема:** При падении во время `json.dump()` лог становится битым.

**Решение:**

```python
import tempfile

def write_sort_log(log_path: str, log_data: dict) -> None:
    """Атомарная запись лога через временный файл."""
    tmp_path = log_path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(log_data, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())  # Сброс на диск
        os.replace(tmp_path, log_path)  # Атомарная замена
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise
```

---

## Этап 2: Мониторинг и конфигурация (P1)

### 2.1. Watchdog вместо polling

**Файлы:** `monitoring/watchdog_monitor.py`

**Решение:** Установить `watchdog` и использовать `Observer` + `FileSystemEventHandler`.

```python
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class SortEventHandler(FileSystemEventHandler):
    def __init__(self, sort_manager: SortManager):
        self.sort_manager = sort_manager

    def on_created(self, event):
        if not event.is_directory:
            self.sort_manager.try_start_sort(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self.sort_manager.try_start_sort(event.src_path)
```

**Зависимость:** `pip install watchdog` → добавить в `requirements.txt`

---

### 2.2. Настраиваемые категории через config.json

**Файлы:** `config.json`, `core/config_loader.py`

**Решение:** Вынести все категории, расширения, синонимы в JSON.

```json
{
  "categories": {
    "Audio_Pro": {
      "extensions": [
        ".wav",
        ".flac",
        ".mp3",
        ".m4a",
        ".ogg",
        ".cue",
        ".flp",
        ".mid",
        ".midi",
        ".sf2"
      ],
      "aliases": ["Аудио", "Музыка", "Music", "Samples"],
      "sort_by_date": true
    },
    "CAD": {
      "extensions": [".dwg", ".dxf", ".step", ".stp"],
      "aliases": ["CAD", "Чертежи"],
      "sort_by_date": false
    }
  },
  "name_patterns": {
    "Docs": ["report", "отчет", "invoice", "счет", "договор", "contract"],
    "Images_Web": ["screenshot", "скриншот", "snip"]
  },
  "monitoring": {
    "use_watchdog": true,
    "poll_interval_ms": 5000
  },
  "dedup": {
    "sample_size_mb": 1,
    "hash_algorithm": "sha256"
  }
}
```

---

## Этап 3: Интерфейс и UX (P2)

### 3.1. Drag & Drop папок

**Файлы:** `gui/drag_drop.py`

**Решение:** Использовать `tkinterdnd2` или кастомную реализацию через `tk.DnD`.

```python
# Регистрация drop target для окна
self.drop_target_register(tk.DnD)
self.dnd_bind('<<Drop>>', self.on_drop)

def on_drop(self, event):
    folder_path = event.data.strip('{}')
    if os.path.isdir(folder_path):
        self.entry_path.delete(0, tk.END)
        self.entry_path.insert(0, folder_path)
```

**Зависимость:** `pip install tkinterdnd2` (или встроенная поддержка Windows)

---

### 3.2. Темы оформления (Blue Neon, Graphite, Cyber)

**Файлы:** `gui/theme_manager.py`

**Решение:** Использовать `ctk.set_default_color_theme()` с кастомными JSON-темами.

```python
THEMES = {
    "System": {"appearance": "system", "theme": "blue"},
    "Dark": {"appearance": "dark", "theme": "blue"},
    "Light": {"appearance": "light", "theme": "blue"},
    "Blue Neon": {"appearance": "dark", "theme": "neon_blue"},
    "Graphite": {"appearance": "dark", "theme": "graphite"},
    "Cyber": {"appearance": "dark", "theme": "cyber"},
}
```

Создать кастомные JSON-темы для customtkinter:

- `neon_blue.json` — синие неоновые оттенки
- `graphite.json` — серо-чёрная минималистичная
- `cyber.json` — зелёный терминальный стиль

---

### 3.3. Блок статистики

**Файлы:** `gui/stats_widget.py`

**Решение:** Добавить виджет с метриками:

```
┌─────────────────────────────────────┐
│  📁 Найдено: 2 456                   │
│  📦 Дубликатов: 132                  │
│  💾 Освобождено: 18.4 ГБ             │
│  ⚡ Скорость: 320 файлов/сек         │
└─────────────────────────────────────┘
```

Обновляется в реальном времени через callback из `sort_directory()`.

---

### 3.4. Таблица операций вместо текстового лога

**Файлы:** `gui/log_table.py`

**Решение:** Заменить `CTkTextbox` на `CTkScrollableFrame` с таблицей:

| Файл      | Категория          | Размер | Действие          |
| --------- | ------------------ | ------ | ----------------- |
| song.mp3  | Audio_Pro          | 8.2 МБ | Перемещён         |
| doc.pdf   | Docs               | 1.1 МБ | Дубликат (удалён) |
| photo.jpg | Photos_RAW/2025-06 | 4.5 МБ | Перемещён         |

---

## Этап 4: ИИ-классификация (P3 — будущая версия)

### 4.1. Классификация по содержимому

**Файлы:** `ai/classifier.py`

**Решение:** Лёгкая модель на базе ключевых слов + filename analysis.

```python
def classify_by_content(filename: str) -> str | None:
    """Классификация файла по имени и расширению с использованием ML."""
    patterns = {
        "Договоры": ["договор", "contract", "соглашение"],
        "Счета": ["invoice", "счет", "bill", "payment"],
        "Фото": ["img_", "dsc_", "photo"],
    }
    name_lower = filename.lower()
    for category, keywords in patterns.items():
        if any(kw in name_lower for kw in keywords):
            return category
    return None
```

В будущем — интеграция с локальными LLM (Ollama, llama.cpp) для OCR и семантического анализа.

---

## Приоритеты и порядок реализации

| Этап   | Задача                                     | Файлы                                  | Сложность |
| ------ | ------------------------------------------ | -------------------------------------- | --------- |
| **P0** | 1.1 `os.rename` → `shutil.move`            | `core/sorter.py`, `core/undo.py`       | Низкая    |
| **P0** | 1.2 Умное хеширование (SHA256 fingerprint) | `core/hasher.py`, `core/sorter.py`     | Средняя   |
| **P0** | 1.3 Lock для авто-слежения                 | `monitoring/*`, `core/sorter.py`       | Низкая    |
| **P0** | 1.4 Атомарная запись лога                  | `core/undo.py`                         | Низкая    |
| **P1** | 2.1 Watchdog мониторинг                    | `monitoring/watchdog_monitor.py`       | Средняя   |
| **P1** | 2.2 Config.json + config_loader            | `config.json`, `core/config_loader.py` | Средняя   |
| **P2** | 3.1 Drag & Drop                            | `gui/drag_drop.py`                     | Средняя   |
| **P2** | 3.2 Темы (Neon, Graphite, Cyber)           | `gui/theme_manager.py`                 | Средняя   |
| **P2** | 3.3 Блок статистики                        | `gui/stats_widget.py`                  | Средняя   |
| **P2** | 3.4 Таблица операций                       | `gui/log_table.py`                     | Высокая   |
| **P3** | 4.1 ИИ-классификация                       | `ai/classifier.py`                     | Высокая   |

---

## Диаграмма архитектуры

```mermaid
flowchart TB
    subgraph GUI["GUI Layer"]
        App["app.py<br/>Главное окно"]
        Theme["theme_manager.py<br/>Темы оформления"]
        Stats["stats_widget.py<br/>Блок статистики"]
        LogTable["log_table.py<br/>Таблица операций"]
        DragDrop["drag_drop.py<br/>Drag & Drop"]
    end

    subgraph Core["Core Layer"]
        Sorter["sorter.py<br/>Логика сортировки"]
        Hasher["hasher.py<br/>Умное хеширование"]
        Undo["undo.py<br/>Откат + атомарный лог"]
        Config["config_loader.py<br/>Загрузка config.json"]
    end

    subgraph Monitoring["Monitoring Layer"]
        Watchdog["watchdog_monitor.py<br/>Watchdog Observer"]
        Poll["poll_monitor.py<br/>Polling fallback"]
    end

    subgraph AI["AI Layer"]
        Classifier["classifier.py<br/>ИИ-классификация"]
    end

    subgraph Storage["Storage"]
        ConfigFile["config.json<br/>Настройки пользователя"]
        SortLog["sort_log.json<br/>Лог операций"]
    end

    App --> Sorter
    App --> Theme
    App --> Stats
    App --> LogTable
    App --> DragDrop
    App --> Watchdog
    App --> Poll

    Sorter --> Hasher
    Sorter --> Undo
    Sorter --> Config
    Sorter --> Classifier

    Config --> ConfigFile
    Undo --> SortLog

    Watchdog --> Sorter
    Poll --> Sorter
```

---

## Зависимости (requirements.txt)

```
customtkinter>=5.2.0
Pillow>=10.0.0
watchdog>=4.0.0
tkinterdnd2>=0.3.0
```
