# PROJECT SESSION STATE

**Обновлено:** 2026-12-07  
**Текущая ветка:** `engineering/gui-lifecycle-stage1`  
**Исходный HEAD:** `4281f1ca1c0da350082a675aafc9b9bee397f059`

## 1. Что сделано
- Выполнен этап 0 по GitHub-репозиторию.
- Проверены PR #3 (open, Draft, unmerged), базовый commit main `fec4d3e1f8c82fba28b709314177e427d7f00b04`, HEAD `4281f1c`, compare (19 ahead, 0 behind), дерево и основные документы.
- Подтверждён успешный CI run #66 для HEAD `4281f1c`.
- Создана отдельная рабочая ветка от этого HEAD.
- Созданы обязательные постоянные документы состояния, истории и тестов.

## 2. Текущий этап
Этап 1 — GUI lifecycle hardening. Первый CI #73 завершился FAIL: 62 passed, 2 failed из-за неполного test double. Fixture исправлен commit `4da1722`; ожидается повторный CI.

## 3. Изменённые файлы
- `SmartSorterPro_v4/gui/app.py`
- `SmartSorterPro_v4/tests/test_gui_lifecycle.py`
- `docs/PROJECT_HEALTH.md`
- `docs/PROJECT_CHANGELOG.md`
- `docs/PROJECT_TEST_REPORT.md`
- `docs/PROJECT_SESSION_STATE.md`

## 4. Исследованные файлы
- `SmartSorterPro_v4/gui/app.py`
- `SmartSorterPro_v4/tests/` (список тестов)
- `docs/PROJECT_HEALTH_AUDIT.md`
- `docs/PROJECT_RISK_REGISTER.md`
- `docs/PROJECT_IMPROVEMENT_ROADMAP.md`
- `docs/PROJECT_MODULE_SCORECARD.md`
- `docs/PLAN_PERSONAL_EDITION_4_2.md`

## 5. Подтверждённые факты GUI
- `_on_close` останавливает PollMonitor и WatchdogMonitor, устанавливает cancellation event.
- `_finish_close_when_idle` ждёт только locks мониторинга, но не `sorting_lock`.
- Ручные sort и Undo запускаются daemon threads.
- Sort/Undo completion callbacks освобождают общий `sorting_lock`.
- Следовательно, закрытие окна может завершить Tcl root до окончания ручной файловой операции. Это AUD-002.

## 6. Тесты
- CI #66: PASS для исходного HEAD `4281f1c`.
- CI #73 на `4d546fa`: compile PASS; pytest FAIL (62 passed, 2 failed). Ошибка в fixture новых GUI-тестов, не в production stack trace.
- Fixture исправлен в `4da1722`; повторный CI ожидается.
- Локальные тесты: не запускались.

## 7. Оставшиеся проблемы
- AUD-001 P0 path traversal в Sorter.
- AUD-002 P1 GUI close lifecycle.
- AUD-003/004 P1 Undo recovery ambiguity / TOCTOU.
- Остальные риски см. `PROJECT_RISK_REGISTER.md`.

## 8. Что нельзя менять без отдельного исследования
- Не переписывать архитектуру сортировщика и Undo.
- Не менять семантику перемещения файлов или формат журнала в рамках GUI этапа.
- Не менять `main`, PR #3 или `main` branch без отдельной необходимости/согласования.
- Не изменять локальные папки `E:\\sort` и `E:\\SmartSorterPro-GitHub`.

## 9. Следующая задача
Дождаться CI на ветке `fix/gui-lifecycle-stage1`; при успехе выполнить анализ diff и обновить статус AUD-002. Ручной desktop smoke test отметить как непроверенный, если интерактивная Windows-среда недоступна.

## 10. Точная точка продолжения
Проверить CI для commit `4da1722033b015a88cbca1d75f923834d10656ac`. Если он зелёный, выполнить diff review и закрыть этап. Если нет, изучить новые логи и исправить причину. Не переходить к Sorter до закрытия GUI этапа.
