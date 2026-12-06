# SmartSorterPro — Сборка установщика

Инструкция по сборке десктопного приложения **SmartSorterPro** в `.exe` и установщик для Windows.

---

## 📋 Требования

### 1. Python 3.10+

Проверьте установку:

```powershell
python --version
```

### 2. Python зависимости

```powershell
pip install customtkinter Pillow pyinstaller
```

### 3. Inno Setup (для создания установщика)

Скачайте и установите **Inno Setup 6+**: https://jrsoftware.org/isdl.php

После установки `iscc.exe` будет доступен в:

- `C:\Program Files (x86)\Inno Setup 6\iscc.exe`
- или добавлен в PATH

---

## 🚀 Быстрая сборка

### Полная сборка (.exe + установщик)

```powershell
.\build.ps1
```

### Только .exe (без установщика)

```powershell
.\build.ps1 -SkipInstaller
```

### Сборка без очистки

```powershell
.\build.ps1 -SkipClean
```

---

## 🔧 Пошаговая сборка вручную

### Шаг 1: Создать иконку (если нужно)

```powershell
python create_icon.py
```

### Шаг 2: Собрать .exe через PyInstaller

```powershell
pyinstaller SmartSorterPro.spec --noconfirm
```

Результат: `dist/SmartSorterPro.exe`

### Шаг 3: Собрать установщик через Inno Setup

```powershell
& "C:\Program Files (x86)\Inno Setup 6\iscc.exe" installer.iss
```

Результат: `Output/SmartSorterPro_Setup_v2.1.0.exe`

---

## 📁 Структура после сборки

```
c:/Users/Tyanda/Desktop/sort/
├── SmartSorterPro.py          # Исходный код
├── SmartSorterPro.spec        # Конфиг PyInstaller
├── icon.ico                   # Иконка приложения
├── installer.iss              # Скрипт Inno Setup
├── build.ps1                  # Скрипт автоматической сборки
├── create_icon.py             # Генератор иконки
├── dist/
│   └── SmartSorterPro.exe     # Готовый .exe
├── Output/
│   └── SmartSorterPro_Setup_v2.1.0.exe  # Установщик
└── build/                     # Временные файлы PyInstaller
```

---

## ⚙️ Параметры установщика

Установщик поддерживает:

- **Выбор языка:** русский / английский (автоопределение)
- **Путь установки:** по умолчанию `C:\Program Files\SmartSorterPro`
- **Ярлык в меню Пуск**
- **Ярлык на рабочем столе** (опционально)
- **Запись в "Установка и удаление программ"**
- **Запуск после установки** (опционально)

---

## 🐛 Возможные проблемы

### 1. Permission denied при сборке

Закройте запущенный `SmartSorterPro.exe` перед сборкой.

### 2. Inno Setup не найден

Установите Inno Setup или используйте `.\build.ps1 -SkipInstaller` для сборки только .exe.

### 3. Большой размер .exe (~50-70 MB)

Это нормально для PyInstaller — он упаковывает весь Python runtime. Использование `upx=True` в .spec помогает уменьшить размер.

### 4. Антивирус ругается на .exe

PyInstaller .exe могут ложно срабатывать. Рекомендуется:

- Добавить файл в исключения антивируса
- Подписать код (code signing certificate)

---

## 📝 Примечания

- Версия приложения: **2.1.0** (указана в `installer.iss`)
- Режим окна: **GUI-only** (без консоли)
- Оптимизация: **optimize=2** (максимальная)
- Сжатие установщика: **LZMA2/ultra64**
