# PROJECT RISK REGISTER

**Дата:** 2026-12-07  
**База:** `docs/personal-edition-4-2-plan` @ `cec9ec7fbfb81beae9e05514eeb758b79f994f6e`

| ID | Приоритет | Модуль / место | Доказательство | Последствие | Решение | Сложность | Риск исправления | Регрессия |
|---|---|---|---|---|---|---|---|---|
| AUD-001 | P0 | `core/sorter.py`, построение `dest_path`; `core/config_loader.py::_deep_merge` | Категория из ключей extensions/name_patterns конкатенируется с корнем без проверки; неизвестные ключи dict сохраняются | Перемещение файлов за пределы выбранной папки; журнал содержит выходящий путь, который Undo отклоняет | Нормализовать и валидировать каждый компонент пути; запретить absolute, drive, UNC, dot segments, ADS; подтвердить commonpath внутри root до журнала и перед move | M | Средний | Windows/POSIX path traversal, алиасы, абсолютные пути, unicode, symlink |
| AUD-002 | P1 | `gui/app.py::_on_close`, `_finish_close_when_idle`, worker threads | Close проверяет только monitor locks; manual sorting lock не проверяется; worker daemon=True | Завершение приложения во время файловой операции, временные файлы/неполная операция | Управляемый task lifecycle, cancel + join/wait, запрет destroy до завершения сортировки и Undo; callbacks должны быть безопасны после close | M | Средний | Закрытие на этапах scan/hash/journal/move/undo |
| AUD-003 | P1 | `core/undo.py::undo_sorting` | При отсутствии dest и существующем src запись удаляется как «не выполнено» | Теряется запись о пропавшем целевом файле или неоднозначном состоянии; восстановление скрывает проблему | Не удалять запись без доказательства; явное состояние журнала/идентификаторы файлов; запросить ручное разрешение неоднозначности | M | Высокий | dest deleted, src recreated, src/dest both missing, повторный Undo |
| AUD-004 | P1 | `core/undo.py::_resolve_journal_path` → move | Повторная проверка не устраняет race после последнего resolve и до системного вызова | Symlink/reparse point race может изменить фактический объект операции | Handle-based Windows API/dirfd подход, запрет reparse points в компонентах или безопасный staging | L | Высокий | Symlink swap stress, junction/reparse point, Windows |
| AUD-005 | P1 | `core/sorter.py`, `core/hasher.py`, `utils/file_utils.py` | Проверка стабильности размера 100 мс предшествует отдельному чтению/копированию; нет проверки file identity до/после | Файл меняется в ходе хеширования/копирования; результат может не соответствовать стабильному исходнику | Проверять stat/file identity до/после; повторять или пропускать изменившийся файл | M | Средний | Параллельная запись/переименование/удаление |
| AUD-006 | P2 | `ai/classifier.py::CONTENT_SIGNATURES` | MP4 содержит два альтернативных magic header в одном списке, цикл требует совпадения всех элементов | Extensionless MP4 не распознаётся по сигнатуре | Представить alternatives как OR, signature parts как AND | S | Низкий | MP4 ftyp variants, truncated header, malformed file |
| AUD-007 | P2 | `core/config_loader.py::_deep_merge`, `sorter.py` | Проверяются типы известных значений верхнего уровня; элементы и неизвестные категории не проверяются | TypeError, некорректные пути, неожиданная классификация/сортировка | Схема с типами элементов, диапазонами, regex validation и миграцией | M | Средний | Fuzz JSON, None/string/list, экстремальные числа |
| AUD-008 | P2 | `monitoring/poll_monitor.py::_run_loop` | Полный callback запускается каждые 5 секунд | Лишний диск I/O, повторная классификация и задержки UI/фоновых потоков | Dirty flag/snapshot/event queue, debounce и единый worker | M | Средний | Нет изменений, массовая загрузка, stop во время scan |
| AUD-009 | P2 | `utils/file_utils.py::is_file_locked` | `time.sleep(0.1)` для каждого файла в реальной сортировке | Нижняя граница около 100 мс на файл; большие папки медленнее | Убрать сериализованную задержку или сделать проверку конфигурируемой и событийной | S | Низкий | Большие папки, файлы в процессе записи, locked files |
| AUD-010 | P2 | `config_loader.py::DEFAULT_CONFIG` | `.flp` присутствует в Audio_Pro раньше Music_Projects | Music_Projects не получает FLP при проходе extensions по порядку | Устранить дубли расширений или задать явный приоритет категории | S | Низкий | Все расширения с дублирующимися категориями |
| AUD-011 | P2 | `requirements.txt`, `dependency_checker.py`, CI | Нет точной фиксации версий; pip install runtime | Невоспроизводимые сборки, неожиданное обновление, ненадёжная установка из frozen app | Lock/constraints; не устанавливать зависимости из packaged EXE; проверять imports | M | Средний | Чистая установка, отсутствие сети, missing optional deps |
| AUD-012 | P3 | `gui/app.py::_run_sorting`, `update_stats` | Передаются `0, 0` для freed_bytes и speed | Интерфейс показывает фиктивные метрики | Либо вычислять корректно, либо убрать показатели | S | Низкий | Проверка отображаемых итогов |
| AUD-013 | P3 | Документация | README/ARCHITECTURE/ROADMAP/USER_GUIDE расходятся по user config path, старым файлам и версиям | Неверные инструкции сопровождения и выпуска | Один источник версии/путей; проверка ссылок и утверждений в CI | S | Низкий | Doc checks, clean install path |
| AUD-014 | P3 | tests | Нет тестов закрытия GUI, polling/watchdog lifecycle, EXE smoke | Регрессии жизненного цикла не ловятся CI | Добавить unit/integration + Windows GUI smoke test | M | Средний | GUI close, timer cancel, observer stop, packaged app |

## Правила приоритизации

- **P0:** блокирует безопасную сортировку до устранения.
- **P1:** исправить до публичного релиза/массовой эксплуатации.
- **P2:** исправить в ближайшем цикле стабилизации.
- **P3:** улучшение сопровождения и UX.
- P4-косметические задачи в этом аудите не выделены: найденные задачи имеют практическое влияние или требуют доказательства перед косметической оценкой.

## Ограничения доказательств

Все пункты подтверждены чтением исходников либо обозначены как риск гонки, который требует стресс-теста. Ни один не выдаётся за результат локального запуска/профилирования. См. `PROJECT_HEALTH_AUDIT.md` для подробностей.


## Обновление статуса — 2026-12-07

- **AUD-002 (P1):** исправление внесено в `fix/gui-lifecycle-stage1`. Close теперь ожидает `sorting_lock`, а completion callbacks не обращаются к UI после начала закрытия. Добавлены regression tests. Статус: **IMPLEMENTED — CI FAIL (2 test-fixture failures); correction pushed, rerun pending**. Не считать окончательно закрытым до зелёного CI и финального diff review.
- **AUD-001 (P0):** OPEN. Не устранён; остаётся первым критическим риском для безопасной эксплуатации.
- Остальные риски AUD-003…AUD-014: OPEN / требуют выполнения соответствующих этапов.
