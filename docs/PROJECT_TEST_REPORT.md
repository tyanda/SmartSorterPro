# PROJECT TEST REPORT

Постоянная история фактически выполненных проверок. Отсутствие записи означает, что проверка не подтверждена.

## 2026-12-07 — Baseline до GUI этапа

| Проверка | Объект / commit | Результат | Примечание |
|---|---|---|---|
| GitHub Actions workflow #66 | `4281f1ca1c0da350082a675aafc9b9bee397f059` | PASS | Windows-latest; install deps, compile, pytest, EXE/installer build, artifact verification |
| GitHub Actions workflow #65 | `cec9ec7fbfb81beae9e05514eeb758b79f994f6e` | PASS | Предыдущий code/test commit; не считать проверкой более поздних изменений |
| Локальный pytest | Текущая сессия | NOT RUN | Локальное окружение/папки не использовались |
| GUI desktop smoke test | Текущая сессия | NOT RUN | Нужен интерактивный Windows desktop |
| EXE запуск после сборки | Run #66 | NOT CONFIRMED | Проверка артефактов успешна, но отдельный интерактивный запуск EXE не подтверждён |
| Git working tree status | Локальные копии | NOT CHECKED | Нет доступа к локальному Git status в этой сессии |

## Открытые проверки

- GUI close во время ручной сортировки и Undo.
- GUI close во время polling/watchdog callback.
- Tk callback после начала закрытия.
- Windows GUI/EXE smoke test.
- Полный тестовый набор после GUI изменений.

## Правило

Записывать PASS только при наличии фактического результата. Ошибки, пропуски и ограничения сохранять в истории; не заменять их зелёным статусом.


## 2026-12-07 — GUI lifecycle regression tests

Добавлены тесты в `SmartSorterPro_v4/tests/test_gui_lifecycle.py`:
- закрытие ждёт ручную сортировку/Undo через `sorting_lock`;
- закрытие ждёт lock PollMonitor;
- закрытие ждёт lock WatchdogMonitor;
- completion callback сортировки при закрытии освобождает lock без обращения к UI;
- completion callback Undo при закрытии освобождает lock без обращения к UI.

**Статус:** код и тесты добавлены; запуск Windows CI для новой ветки ожидается. PASS пока не присваивается.
