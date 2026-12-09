# SmartSorterPro — UI Event Dispatcher Foundation

**Status:** Implemented and Windows CI verified  
**Date:** 2026-12-09  
**Branch:** `main`  
**Implementation commit:** `29da8626712ff90ee5d1f9fb7eddd3a69b08cbc5`  
**Test-fixture follow-up:** `2b3b5f0f1edafa525e3e07d92f64b2e668794a07`

## Goal

Remove worker-thread calls to Tkinter's `after()` for sorting and Undo completion delivery. Workers must publish data-only events; the Tk main thread owns all widget updates and callback scheduling.

## Implementation

New module: `SmartSorterPro_v4/gui/services/ui_event_dispatcher.py`.

- `UIEvent` is a frozen event envelope with a non-empty name and tuple payload.
- `UIEventDispatcher` uses `queue.SimpleQueue` with a lock-protected close gate.
- `publish()` is safe from worker threads and returns `False` after close.
- `drain()` returns FIFO events on the consuming thread with a bounded per-call count.
- `close()` rejects new events but leaves already queued events readable.

Current event types:
- `stats`: file count, duplicate count, error count and measured pass rate.
- `sorting_done`: sorting/analysis completion counters and dry-run flag.
- `undo_done`: restored/error counters.

The existing 50 ms UI pump drains events and calls `update_stats`, `_sorting_done` and `_undo_done` on the main thread. The worker methods no longer call `self.after()`.

## Shutdown behavior

The event queue must not be closed at the instant the user requests application close. A worker may still need to publish its completion event, which is what allows the main thread to release the operation lock.

The current shutdown sequence therefore:
1. Marks the application as closing, cancels the normal visual pump and requests operation cancellation.
2. Stops Polling and Watchdog, then detaches the UI log handler.
3. `_finish_close_when_idle()` drains completion events in shutdown mode. It discards visual/stat events and releases the sorting lock for sorting/Undo completion events without touching widgets.
4. If an operation or monitor lock remains held, it schedules another main-thread close check.
5. Once all locks are idle, it closes the dispatcher and destroys the Tk root.

This avoids replacing cross-thread `after()` with a queue while accidentally deadlocking the close path.

## Tests and Windows CI

Workflow: [Windows tests and release build, run #171](https://github.com/tyanda/SmartSorterPro/actions/runs/48213865734).

Verified:
- `python -m compileall -q .`: success.
- `python -m pytest -q tests`: **147 passed in 5.27s**.
- Inno Setup install step: success.
- v4 EXE and installer build: success.
- release artifact size verification: success.
- packaged EXE smoke test: success.
- interactive CI install, executable smoke test and uninstall: success.
- user settings sentinel survived uninstall unchanged.

The first run identified one outdated `FakeApp` in the existing progress-pump test; it did not implement the newly invoked dispatcher method. The production code compiled and the other 146 tests passed. The test double was updated in the follow-up commit and the full workflow rerun passed.

## Scope and remaining limitations

- No sorter, Undo, journal, path-safety, Project Protection, monitoring algorithm or configuration behavior was changed.
- No runtime dependency was added.
- The application is still using its existing single-screen GUI. The new multi-view shell and Dashboard are not yet implemented.
- This CI run does not replace manual interactive GUI testing on the owner's Windows machine, especially close-during-sort/Undo/monitor scenarios.

## Changed files

- `SmartSorterPro_v4/gui/services/__init__.py`
- `SmartSorterPro_v4/gui/services/ui_event_dispatcher.py`
- `SmartSorterPro_v4/gui/app.py`
- `SmartSorterPro_v4/tests/test_ui_event_dispatcher.py`
- `SmartSorterPro_v4/tests/test_gui_lifecycle.py`
- `docs/ARCHITECTURE.md`
- `docs/AI/PROJECT_CONTEXT.md`
