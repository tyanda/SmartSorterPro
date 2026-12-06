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


## CI #73 — 2026-12-07 — FAIL

- Commit: `4d546fae48a00f53d23ae0036a54ab6bd964bd94`.
- Python compile: PASS.
- Pytest: **62 passed, 2 failed**.
- Both failures were in the new GUI lifecycle tests: the test double scheduled `self._finish_close_when_idle` without binding that method on its `SimpleNamespace`. The production code path reached the expected reschedule branch; the test fixture was incomplete.
- Build/installer steps were skipped because pytest failed.
- Corrective test-fixture commit: `4da1722033b015a88cbca1d75f923834d10656ac`. A new CI run is required; no passing result is claimed yet.
