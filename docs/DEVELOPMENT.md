# Разработка и тестирование

## Среда

Целевая платформа — Windows 10/11. Используйте Python 3.10+ и виртуальное окружение.

```powershell
Set-Location <путь-к-репозиторию>
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\SmartSorterPro_v4\requirements.txt
```

## Запуск

```powershell
python .\SmartSorterPro_v4\main.py
```

## Тесты безопасности

Тесты находятся в `SmartSorterPro_v4/tests/`. Запуск из корня репозитория:

```powershell
$env:PYTHONPATH = (Resolve-Path .\SmartSorterPro_v4).Path
python -m pytest .\SmartSorterPro_v4\tests\test_data_safety.py .\SmartSorterPro_v4\tests\test_project_protection.py -q
Remove-Item Env:\PYTHONPATH
```

Если pytest не установлен:

```powershell
uvx --with pytest pytest .\SmartSorterPro_v4\tests\test_data_safety.py .\SmartSorterPro_v4\tests\test_project_protection.py -q
```

GitHub Actions workflow `.github/workflows/windows-tests.yml` выполняет компиляцию модулей и полный набор тестов v4 на Windows. Также workflow собирает EXE и установщик через PyInstaller и Inno Setup. Ручная проверка GUI и сценариев установки на чистой пользовательской Windows-машине остаётся отдельным этапом.

## Полный набор тестов

```powershell
$env:PYTHONPATH = (Resolve-Path .\SmartSorterPro_v4).Path
python -m pytest .\SmartSorterPro_v4\tests -q
Remove-Item Env:\PYTHONPATH
```

## Проверка синтаксиса и diff

```powershell
python -m py_compile .\SmartSorterPro_v4\core\sorter.py .\SmartSorterPro_v4\core\undo.py
git diff --check
```

## Правила изменения

- Не смешивайте рабочую копию `E:\sort` и GitHub-копию `E:\SmartSorterPro-GitHub` без явного переноса и повторной проверки.
- Не используйте `git clean`, `git reset --hard` или массовое удаление build/dist без проверки содержимого.
- Не изменяйте `sort_log.json` во время незавершённой операции.
- Для изменений сортировки добавляйте тесты сохранности исходника, конфликтов назначения, карантина и восстановления после сбоя.
- Для Project Protection проверяйте как истинные признаки проекта, так и ложные срабатывания.
- Перед коммитом проверяйте `git status --short`, `git diff --check` и оба набора тестов.
