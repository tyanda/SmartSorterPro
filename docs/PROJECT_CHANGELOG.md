# PROJECT CHANGELOG

Журнал инженерных этапов SmartSorterPro v4. История не удаляется.

## 2026-12-07 — Этап 0: предварительная проверка и baseline

**Ветка:** `engineering/gui-lifecycle-stage1`  
**Исходный commit:** `4281f1ca1c0da350082a675aafc9b9bee397f059`

### Изменённые файлы
- Добавлен `docs/PROJECT_HEALTH.md`.
- Добавлен `docs/PROJECT_CHANGELOG.md`.
- Добавлен `docs/PROJECT_TEST_REPORT.md`.
- Добавлен `docs/PROJECT_SESSION_STATE.md`.

### Изменения
- Зафиксировано подтверждённое состояние PR, ветки и CI.
- Создан постоянный baseline состояния проекта и сессионный checkpoint.
- Уточнено, что локальные папки не исследовались и не изменялись.

### Исправления
- Код приложения не изменялся.

### Проверки
- GitHub repository metadata, PR #3, compare main..feature, tree и ключевые документы прочитаны.
- GitHub Actions #66 для commit `4281f1c`: success; все шаги workflow завершены успешно.
- Локальные тесты не запускались.

### Побочные эффекты
- Только документация; runtime поведение не менялось.

## 2026-12-07 — Этап 1: GUI lifecycle hardening

Статус: [~] В работе. Подробности будут добавлены после реализации и проверки.


### Реализация GUI lifecycle hardening (2026-12-07)

**Ветка:** `fix/gui-lifecycle-stage1`

**Изменённые файлы:**
- `SmartSorterPro_v4/gui/app.py`
- Добавлен `SmartSorterPro_v4/tests/test_gui_lifecycle.py`

**Что изменено:**
- `_finish_close_when_idle` теперь ожидает освобождения `sorting_lock` вместе с lock PollMonitor и WatchdogMonitor.
- `_sorting_done` и `_undo_done` освобождают общий lock и завершаются без обращения к UI/модальным окнам, если приложение уже закрывается.

**Исправленная проблема:** AUD-002, уничтожение Tk root до завершения ручной сортировки или Undo.

**Тесты:** добавлены 4 regression tests; фактический результат CI ожидается.

**Побочные эффекты:** при закрытии окна приложение остаётся в цикле ожидания, пока файловая операция безопасно не завершится. Пользовательские операции не прерываются принудительным уничтожением UI.


### CI #73: неудачная первая проверка GUI-тестов (2026-12-07)

- Commit `4d546fa`: compileall прошёл; pytest: 62 passed, 2 failed.
- Причина: тестовый объект `SimpleNamespace` не имел привязанного метода повторного callback `_finish_close_when_idle`.
- Исправлен test fixture в commit `4da1722`. Производственный код по этому stack trace менять не потребовалось.
- Следующий шаг: повторный Windows CI и проверка полного результата.
