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
Этап 1 — GUI lifecycle. Исследование кода выполнено; исправление ещё не внесено.

## 3. Исследованные файлы
- `SmartSorterPro_v4/gui/app.py`
- `SmartSorterPro_v4/tests/` (список тестов)
- `docs/PROJECT_HEALTH_AUDIT.md`
- `docs/PROJECT_RISK_REGISTER.md`
- `docs/PROJECT_IMPROVEMENT_ROADMAP.md`
- `docs/PROJECT_MODULE_SCORECARD.md`
- `docs/PLAN_PERSONAL_EDITION_4_2.md`

## 4. Подтверждённые факты GUI
- `_on_close` останавливает PollMonitor и WatchdogMonitor, устанавливает cancellation event.
- `_finish_close_when_idle` ждёт только locks мониторинга, но не `sorting_lock`.
- Ручные sort и Undo запускаются daemon threads.
- Sort/Undo completion callbacks освобождают общий `sorting_lock`.
- Следовательно, закрытие окна может завершить Tcl root до окончания ручной файловой операции. Это AUD-002.

## 5. Тесты
- CI #66: PASS для исходного HEAD `4281f1c`.
- Локальные тесты: не запускались.
- Новые GUI lifecycle tests: ещё не созданы.

## 6. Оставшиеся проблемы
- AUD-001 P0 path traversal в Sorter.
- AUD-002 P1 GUI close lifecycle.
- AUD-003/004 P1 Undo recovery ambiguity / TOCTOU.
- Остальные риски см. `PROJECT_RISK_REGISTER.md`.

## 7. Что нельзя менять без отдельного исследования
- Не переписывать архитектуру сортировщика и Undo.
- Не менять семантику перемещения файлов или формат журнала в рамках GUI этапа.
- Не менять `main`, PR #3 или `main` branch без отдельной необходимости/согласования.
- Не изменять локальные папки `E:\\sort` и `E:\\SmartSorterPro-GitHub`.

## 8. Следующая задача
Усилить закрытие GUI: дождаться освобождения `sorting_lock` наряду с monitor locks; при `_closing` completion callbacks должны освободить lock и завершиться без показа модальных окон/обновления уничтожаемого UI. Добавить узкие регрессионные тесты.

## 9. Точная точка продолжения
Открыть `SmartSorterPro_v4/gui/app.py` методы `_finish_close_when_idle`, `_sorting_done`, `_undo_done`; реализовать и протестировать закрытие во время manual sort/Undo. После тестов обновить все шесть обязательных документов, запустить Windows CI и записать точный SHA/run URL. Не переходить к Sorter до завершения GUI этапа.
