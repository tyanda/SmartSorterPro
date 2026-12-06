# План объединения SmartSorterPro v4

## Анализ текущего состояния

### SmartSorterPro.py (v4.3.3 — монолит, 871 строка)

**Сильные стороны:**

- Проверка зависимостей с GUI (customtkinter, Pillow, pillow-heif)
- Конфиг в `~/.smartsorter_config.json`
- HEIC поддержка через pillow-heif
- BLAKE2b хеширование (быстрее MD5)
- Проверка блокировки файлов (размер за 100мс)
- Undo сортировки
- Dry-run режим
- Прогресс-бар
- Авто-слежение (polling)
- Тема: System/Dark/Light

**Слабые стороны:**

- Всё в одном файле — трудно поддерживать
- `os.rename()` — не работает между дисками
- MD5 для дедупликации (полный хеш всего файла)
- Нет блокировки гонок в авто-слежении
- Нет атомарной записи лога
- Нет ИИ-классификации
- Нет статистики (дубликаты, скорость)
- Нет кнопки "Отмена"
- Нет Drag & Drop

### SmartSorterPro_v3/ (модульная архитектура)

**Сильные стороны:**

- Модульная структура (core/, gui/, ai/, monitoring/)
- `shutil.move` для кросс-дискового перемещения
- Многоуровневый fingerprint (SHA256: размер → partial → полный)
- `threading.Lock()` с `blocking=False` для защиты от гонок
- Атомарная запись лога через `.tmp` + `os.replace()`
- ИИ-классификация (семантические паттерны + сигнатуры содержимого)
- Статистика (файлы, дубликаты, скорость)
- Кнопка "Отмена" через `threading.Event`
- Настраиваемые категории через `config.json`
- 6 тем (System, Dark, Light, Blue Neon, Graphite, Cyber)
- Drag & Drop (tkinterdnd2)

**Слабые стороны:**

- Нет проверки зависимостей при запуске
- Нет HEIC поддержки
- Нет конфига в `~/.smartsorter_config.json`
- Нет BLAKE2b (использует SHA256)
- Нет проверки блокировки файлов по размеру
- Нет `pillow_heif.register_heif_opener()`
- Не завершены: watchdog_monitor.py, theme_manager.py, stats_widget.py, log_table.py, drag_drop.py

## Архитектура v4

```
SmartSorterPro_v4/
├── main.py                          # Точка входа + проверка зависимостей
├── config.json                      # Пользовательские настройки
├── requirements.txt                 # Зависимости
├── core/
│   ├── __init__.py
│   ├── sorter.py                    # Логика сортировки (из v3)
│   ├── hasher.py                    # BLAKE2b fingerprint (из v4.3.3 + v3)
│   ├── undo.py                      # Атомарный откат (из v3)
│   └── config_loader.py             # Загрузка config.json (из v3)
├── gui/
│   ├── __init__.py
│   ├── app.py                       # Главное окно (из v3, улучшенный)
│   ├── theme_manager.py             # 6 тем (из v3)
│   ├── stats_widget.py              # Блок статистики (из v3)
│   ├── log_table.py                 # Таблица операций (из v3)
│   └── drag_drop.py                 # Drag & Drop (из v3)
├── monitoring/
│   ├── __init__.py
│   ├── poll_monitor.py              # Polling-монитор (из v3)
│   └── watchdog_monitor.py          # Watchdog-монитор (новый)
├── ai/
│   ├── __init__.py
│   └── classifier.py                # ИИ-классификация (из v3)
└── utils/
    ├── __init__.py
    ├── dependency_checker.py        # Проверка зависимостей (из v4.3.3)
    └── file_utils.py                # is_locked, get_photo_date (из v4.3.3 + v3)
```

## Что берём из каждой версии

### Из SmartSorterPro.py (v4.3.3):

1. **Проверка зависимостей** (`check_dependencies_gui`) — красивое окно с установкой
2. **HEIC поддержка** — `pillow_heif.register_heif_opener()`
3. **BLAKE2b хеширование** — быстрее SHA256
4. **Проверка блокировки файлов** — изменение размера за 100мс
5. **Конфиг в `~/.smartsorter_config.json`** — сохранение последнего пути
6. **Обработка конфликтов** — rename_with_counter (более надёжная)

### Из SmartSorterPro_v3/:

1. **Модульная архитектура** — core/, gui/, ai/, monitoring/
2. **`shutil.move`** — кросс-дисковое перемещение
3. **Многоуровневый fingerprint** — размер → partial → полный
4. **`threading.Lock()` с `blocking=False`** — защита от гонок
5. **Атомарная запись лога** — `.tmp` + `os.replace()`
6. **ИИ-классификация** — семантические паттерны + сигнатуры содержимого
7. **Статистика** — файлы, дубликаты, скорость
8. **Кнопка "Отмена"** — через `threading.Event`
9. **Настраиваемые категории** — через `config.json`
10. **6 тем** — System, Dark, Light, Blue Neon, Graphite, Cyber
11. **Drag & Drop** — tkinterdnd2

## Пошаговый план реализации

### Шаг 1: Создать структуру директории SmartSorterPro_v4

- Создать все папки: `core/`, `gui/`, `monitoring/`, `ai/`, `utils/`
- Создать `__init__.py` во всех пакетах

### Шаг 2: Утилиты (utils/)

- `dependency_checker.py` — перенести из SmartSorterPro.py с улучшениями
- `file_utils.py` — `is_file_locked()`, `get_photo_date()`, `get_self_filenames()`

### Шаг 3: Конфигурация (core/config_loader.py)

- Взять из v3 как основу
- Добавить поддержку `~/.smartsorter_config.json` для сохранения последнего пути
- Добавить поле `last_directory` в конфиг

### Шаг 4: Хеширование (core/hasher.py)

- Взять из v3 многоуровневый fingerprint
- Заменить SHA256 на BLAKE2b (из v4.3.3) для производительности
- Сохранить трёхуровневую логику: размер → partial → полный

### Шаг 5: Сортировка (core/sorter.py)

- Взять из v3 как основу
- Добавить проверку блокировки файлов из v4.3.3 (изменение размера за 100мс)
- Добавить HEIC поддержку в `get_photo_date()`
- Интегрировать BLAKE2b из hasher.py

### Шаг 6: Откат (core/undo.py)

- Взять из v3 (атомарная запись лога, shutil.move)
- Добавить обработку ошибок из v4.3.3

### Шаг 7: ИИ-классификация (ai/classifier.py)

- Взять из v3 полностью (семантические паттерны + сигнатуры содержимого)
- Дописать недостающие функции `ai_classify()` и `get_semantic_subfolder()`

### Шаг 8: Мониторинг (monitoring/)

- `poll_monitor.py` — взять из v3
- `watchdog_monitor.py` — создать на основе плана из v3_refactoring_plan.md

### Шаг 9: GUI (gui/app.py)

- Взять из v3 как основу
- Добавить проверку зависимостей при запуске (из utils/dependency_checker.py)
- Добавить сохранение последнего пути в конфиг
- Улучшить обработку ошибок

### Шаг 10: Точка входа (main.py)

- Создать main.py с проверкой зависимостей и запуском приложения
- Добавить проверку зависимостей ДО импорта customtkinter

### Шаг 11: config.json

- Взять из v3, добавить новые категории из v4.3.3
- Добавить `last_directory` поле

### Шаг 12: requirements.txt

- Составить список всех зависимостей

## Ключевые изменения относительно v3

1. **BLAKE2b вместо SHA256** — быстрее на 30-40%
2. **Проверка блокировки файлов** — изменение размера за 100мс
3. **HEIC поддержка** — pillow_heif.register_heif_opener()
4. **Сохранение последнего пути** — в `~/.smartsorter_config.json`
5. **Watchdog монитор** — реакция на реальные события ФС
6. **Проверка зависимостей** — красивое окно с установкой

## Ключевые изменения относительно v4.3.3 (монолит)

1. **Модульная архитектура** — разделение на 6 пакетов
2. **Кросс-дисковое перемещение** — shutil.move вместо os.rename
3. **Многоуровневый fingerprint** — вместо полного MD5
4. **Защита от гонок** — threading.Lock() с blocking=False
5. **Атомарная запись лога** — .tmp + os.replace()
6. **ИИ-классификация** — семантические паттерны + сигнатуры
7. **Статистика** — файлы, дубликаты, скорость
8. **Кнопка "Отмена"** — threading.Event
9. **6 тем** — вместо 3
10. **Drag & Drop** — tkinterdnd2
11. **Настраиваемые категории** — config.json
