# План создания установщика для SmartSorterPro

## 1. Текущее состояние проекта

**SmartSorterPro** — десктопное приложение на Python для сортировки файлов по категориям.

- **Язык:** Python 3.10.11
- **GUI:** customtkinter (темизированный tkinter)
- **Сборка:** PyInstaller 6.21.0 → единый .exe файл
- **Текущий .exe:** `dist/SmartSorterPro.exe` (console mode)
- **Размер:** ~50-70 MB (из-за bundled Python + библиотек)

### Проблемы текущей сборки:

1. `console=True` — при запуске открывается консольное окно + GUI
2. Нет иконки приложения
3. `optimize=1` — не максимальная оптимизация
4. Нет установщика — пользователь должен вручную копировать .exe
5. Нет ассоциации с файлами / добавления в PATH

---

## 2. Цель

Создать профессиональный установщик для Windows, который:

- Упаковывает приложение в один .exe через PyInstaller (улучшенный)
- Создает инсталлятор через **Inno Setup** (рекомендуется) или **NSIS**
- Добавляет иконку в меню Пуск
- Создает ярлык на рабочем столе (опционально)
- Добавляет запись в "Установка и удаление программ"
- Позволяет выбрать путь установки

---

## 3. Предварительные требования (что нужно установить)

### 3.1. Python зависимости (уже установлены):

- `customtkinter`
- `Pillow` (PIL)
- `pyinstaller`

### 3.2. Inno Setup (нужно установить):

- Скачать: https://jrsoftware.org/isdl.php
- Установить: `Inno Setup 6.x` (бесплатно)
- После установки `iscc.exe` будет доступен в PATH или в `C:\Program Files (x86)\Inno Setup 6\iscc.exe`

---

## 4. Пошаговый план реализации

### Шаг 1: Создать иконку приложения

- **Файл:** `icon.ico` (в корне проекта)
- **Требования:**
  - Формат .ico (может быть конвертирован из .png)
  - Минимум 32x32, желательно 256x256
  - Можно сгенерировать через Python (PIL) или онлайн-конвертер
- **Содержание:** иконка, отражающая сортировку/организацию файлов

### Шаг 2: Обновить SmartSorterPro.spec

- **Изменения:**
  - `console=False` — убрать консольное окно (GUI-only режим)
  - `icon='icon.ico'` — добавить иконку
  - `optimize=2` — максимальная оптимизация байткода
  - Добавить `excludes` для уменьшения размера (ненужные модули)
  - Рассмотреть `onefile=True` (один .exe) или `onedir=False`

### Шаг 3: Создать build.ps1 (скрипт автоматической сборки)

- **Действия:**
  1. Очистка старых папок `build/` и `dist/`
  2. Запуск PyInstaller: `pyinstaller SmartSorterPro.spec`
  3. Проверка, что .exe создан
  4. Запуск Inno Setup: `iscc installer.iss`
  5. Готовый установщик в папке `Output/`

### Шаг 4: Создать installer.iss (Inno Setup скрипт)

- **Параметры установщика:**
  - Название: `SmartSorterPro`
  - Версия: `2.1.0` (из кода)
  - Издатель: (имя пользователя)
  - Default путь: `{pf}\SmartSorterPro`
  - Ярлык в меню Пуск
  - Ярлык на рабочем столе (опционально)
  - Запись в "Установка и удаление программ"
  - Иконка установщика

### Шаг 5: Создать README_installer.md

- Инструкция по сборке установщика
- Список необходимых инструментов
- Команды для сборки

---

## 5. Архитектура сборки

```mermaid
flowchart TD
    A[SmartSorterPro.py] --> B[PyInstaller\nSmartSorterPro.spec]
    B --> C[dist/SmartSorterPro.exe]
    C --> D[Inno Setup\ninstaller.iss]
    D --> E[Output/SmartSorterPro_Setup.exe]

    F[icon.ico] --> B
    F --> D

    G[build.ps1] --> B
    G --> D
```

---

## 6. Структура файлов после реализации

```
c:/Users/Tyanda/Desktop/sort/
├── SmartSorterPro.py          # Основной код приложения
├── SmartSorterPro.spec        # Обновленный spec файл
├── icon.ico                   # Иконка приложения (новый)
├── installer.iss              # Inno Setup скрипт (новый)
├── build.ps1                  # Скрипт автоматической сборки (новый)
├── README_installer.md        # Инструкция по сборке (новый)
├── dist/                      # Сюда собирается .exe
│   └── SmartSorterPro.exe
├── Output/                    # Сюда собирается установщик
│   └── SmartSorterPro_Setup.exe
└── plans/
    └── installer_plan.md      # Этот план
```

---

## 7. Детали installer.iss

```iss
#define MyAppName "SmartSorterPro"
#define MyAppVersion "2.1.0"
#define MyAppPublisher "Your Name"
#define MyAppExeName "SmartSorterPro.exe"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
OutputDir=Output
OutputBaseFilename=SmartSorterPro_Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{commondesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: desktopicon; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch SmartSorterPro"; Flags: postinstall nowait skipifsilent
```

---

## 8. Оптимизация .spec файла

```python
# Ключевые изменения в SmartSorterPro.spec:
exe = EXE(
    ...
    console=False,        # Было True — убрать консоль
    icon='icon.ico',      # Добавить иконку
    ...
)
# Добавить optimize=2
a = Analysis(
    ...
    optimize=2,           # Было optimize=1
    ...
)
```

---

## 9. Риски и замечания

1. **Размер .exe:** PyInstaller собирает весь Python + библиотеки → ~50-70 MB. Это нормально.
2. **Антивирусы:** .exe собранный PyInstaller может ложно срабатывать. Рекомендуется подписать код (code signing) или добавить в исключения.
3. **Inno Setup:** Бесплатный, но требует установки. Альтернатива — NSIS (тоже бесплатный).
4. **Права администратора:** Установщик требует прав администратора для установки в `Program Files`. Можно настроить установку для текущего пользователя (`{userpf}`).

---

## 10. Проверка и тестирование

После сборки установщика необходимо проверить:

1. Установка проходит без ошибок
2. Приложение запускается из меню Пуск
3. Приложение запускается с рабочего стола
4. Удаление через "Установка и удаление программ" работает
5. Приложение корректно работает (сортировка, анализ, откат, мониторинг)
6. Нет консольного окна при запуске
