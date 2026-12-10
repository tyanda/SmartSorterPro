# SmartSorterPro

SmartSorterPro — настольное приложение для Windows, которое раскладывает файлы выбранной папки по категориям. Актуальная модульная версия — **SmartSorterPro v4**.

> Статус: проект в разработке. Windows CI проверяет тесты и сборку EXE/установщика v4. Перед публикацией релиза всё ещё требуется ручная проверка на чистой Windows-машине. См. [сборку и выпуск](docs/BUILD_RELEASE.md).

## Возможности v4

- Сортировка файлов верхнего уровня выбранной папки по расширению, имени и правилам классификатора.
- Категории и псевдонимы папок настраиваются в `SmartSorterPro_v4/config.json`.
- Предварительный анализ без перемещения файлов (`dry_run`).
- Проверка дубликатов по размеру, частичному и полному BLAKE2b.
- Дубликаты перемещаются в `.SmartSorterPro_Quarantine`, а не удаляются безвозвратно.
- Журнал `sort_log.json` поддерживает откат и защищает от перезаписи исходных файлов.
- Project Protection защищает Git-, программные и творческие проекты.
- Фоновая сортировка, отмена, прогресс и режим слежения.
- Новый интерфейс SmartSorterPro UI: Dashboard, Analysis, Sorting, Protection, History, Recovery Journal, Monitoring и Settings.
- Для дат изображений используется EXIF, если метаданные доступны; HEIC зависит от `pillow-heif`.

Классификатор использует правила, регулярные выражения, имена и сигнатуры содержимого. Это эвристическая классификация, а не обученная ML-модель и не облачный ИИ.

## Требования

- Windows 10/11.
- Python 3.10 или новее.
- Диапазоны совместимости перечислены в `SmartSorterPro_v4/requirements.txt`; проверенный набор Windows CI закреплён в `SmartSorterPro_v4/requirements-lock.txt`.
- Версия приложения, EXE и установщика берётся из корневого файла `VERSION`.

## Установка и запуск

```powershell
git clone https://github.com/tyanda/SmartSorterPro.git
Set-Location SmartSorterPro
python -m pip install -r .\SmartSorterPro_v4\requirements-lock.txt
python .\SmartSorterPro_v4\main.py
```

Активный исходный код находится в `SmartSorterPro_v4/`. Устаревшие исходники v3 и корневой монолит не входят в активную сборку v4.

## Безопасность

1. Перед реальной сортировкой используйте «Анализ».
2. Не удаляйте `sort_log.json`, пока не завершён откат или не проверены операции.
3. Проверяйте содержимое карантина перед ручной очисткой.
4. Не запускайте сортировку корня диска или общей папки с проектами без предварительного анализа.
5. Категории, aliases и подпапки классификатора проходят проверку как отдельные компоненты пути; назначения, разрешающиеся за пределы выбранной папки, блокируются.
6. Журнал Undo проверяется целиком до отката: абсолютные пути, traversal, системные имена и выход через symlink/reparse point блокируются; исходник должен быть файлом верхнего уровня, назначение — находиться в подпапке.
7. Сортировщик обрабатывает только обычные файлы непосредственно в выбранной папке; исходные symlink и Windows reparse points пропускаются, корень через такую ссылку не принимается.
8. Сортировка, автоматический мониторинг и Undo используют общую блокировку файловых операций.

Project Protection включена по умолчанию. Она проверяет выбранную папку, родительские каталоги и непосредственные подпапки. Подробности — в [руководстве пользователя](docs/USER_GUIDE.md).

## Тесты

Из корня репозитория:

```powershell
$env:PYTHONPATH = (Resolve-Path .\SmartSorterPro_v4).Path
python -m pytest .\SmartSorterPro_v4\tests -q
Remove-Item Env:\PYTHONPATH
```

GitHub Actions запускает компиляцию модулей и полный набор тестов v4 на Windows. Результат последнего запуска см. во вкладке Actions.

## Документация

- [Руководство пользователя](docs/USER_GUIDE.md)
- [Архитектура](docs/ARCHITECTURE.md)
- [Разработка и тестирование](docs/DEVELOPMENT.md)
- [Ручная приёмка Windows 4.2.0](docs/verification/SMARTSORTERPRO_WINDOWS_MANUAL_ACCEPTANCE_4_2.md)
- [Стресс-приёмка 20K Cancel → Undo](docs/verification/SMARTSORTERPRO_20K_CANCEL_UNDO_2026-12-09.md)
- [Сборка и выпуск](docs/BUILD_RELEASE.md)
- [Дорожная карта](docs/ROADMAP.md)
- [Полная документация UI/UX-редизайна](docs/design/README.md)
- [UI/UX Skill](.agents/skills/ui-ux-design/SKILL.md) · [адаптер SmartSorterPro](.agents/skills/ui-ux-design/SMARTSORTERPRO-ADAPTER.md)

## Лицензия

Лицензия в репозитории не назначена.
