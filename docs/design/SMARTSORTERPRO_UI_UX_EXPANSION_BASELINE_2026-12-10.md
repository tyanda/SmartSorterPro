# SmartSorterPro UI/UX Expansion — Baseline Report

**Audit date:** 2026-12-10  
**Repository:** `tyanda/SmartSorterPro`  
**Working branch:** `main`  
**Reference HEAD at source-inventory completion (before baseline-report finalization):** `1ae333dd341c6d1c93d81309f872212e19a2306f`  
**Source baseline tested by CI:** `81c906391faf66473d0de952d0a1dc097059c379`  
**Application:** SmartSorterPro v4, `SmartSorterPro_v4/`  
**Platform target:** Windows 10/11; CI Python 3.12.10

## 1. Baseline verification

The Windows workflow ran against source commit `81c906391faf66473d0de952d0a1dc097059c379`. The current `main` HEAD is `816f58d1b11b34640e31355337c83ac741941e16`; that later commit changes only the implementation-plan documentation. Therefore the application source tested by CI is identical to the source at current HEAD.

**GitHub Actions run:** [Windows tests and release build #282](https://github.com/tyanda/SmartSorterPro/actions/runs/48461631712)

**Result:** Success.

| Check | Result |
|---|---|
| Install locked dependencies | Passed |
| `pip check` | No broken requirements |
| `python -m compileall -q .` | Passed |
| `python -m pytest -q tests` | **171 passed in 2.70s** |
| Install Inno Setup | Passed |
| Build v4 EXE and installer | Passed |
| Verify release artifacts | Passed |
| Packaged EXE `--smoke-test` | Passed |
| Install, smoke-test and uninstall | Passed |
| Preserve user settings during uninstall | Passed |

The CI run verifies compilation, automated tests and packaging on a Windows runner. It does **not** establish owner-desktop visual acceptance, display-scaling behavior, full keyboard-only usability, Drag & Drop behavior across real desktop environments, or long-path behavior beyond the CI smoke coverage.

A local checkout/test run was not performed in this session. The source and repository state were inspected through the connected GitHub repository; a direct clone from the current execution environment was unavailable because GitHub DNS/network access was blocked. The CI result above is the actual executed test evidence, not a locally inferred result.

## 2. Active source structure

The active implementation is modular. The root legacy monolith and `SmartSorterPro_v3/` are historical and out of scope.

- `SmartSorterPro_v4/core/`: `config_loader.py`, `hasher.py`, `operation_lock.py`, `path_utils.py`, `sorter.py`, `undo.py`.
- `SmartSorterPro_v4/ai/classifier.py`: deterministic heuristic classification; not a trained ML/LLM model.
- `SmartSorterPro_v4/gui/app.py`: application orchestration, worker lifecycle, view routing, progress/event handling, monitoring integration.
- `SmartSorterPro_v4/gui/services/ui_event_dispatcher.py`: thread-safe event queue; UI handlers consume events on the Tk main thread.
- `SmartSorterPro_v4/gui/shell/`: Application Shell, header and navigation.
- `SmartSorterPro_v4/gui/views/`: Dashboard, Analysis, Sorting, Protection, Recovery Journal, Monitoring and Settings.
- `SmartSorterPro_v4/gui/theme/`: color, typography, metrics and aggregate tokens.
- `SmartSorterPro_v4/gui/components/`: reusable metric/surface components.
- `SmartSorterPro_v4/monitoring/`: Polling and Watchdog implementations.
- `SmartSorterPro_v4/tests/`: 14 test modules.

The 14 current test modules are:

1. `test_classifier_safety.py`
2. `test_data_safety.py`
3. `test_file_utils.py`
4. `test_gui_lifecycle.py`
5. `test_operation_lock.py`
6. `test_path_safety.py`
7. `test_project_protection.py`
8. `test_release_smoke.py`
9. `test_ui_event_dispatcher.py`
10. `test_ui_theme_tokens.py`
11. `test_ui_view_registry.py`
12. `test_ui_worker_boundaries.py`
13. `test_undo_config_safety.py`
14. `test_version_consistency.py`

## 3. Confirmed current behavior and expansion gaps

### Analysis and sorting

- `core.sorter.sort_directory(directory_path, silent=False, dry_run=False, progress_callback=None, cancel_flag=None)` returns the legacy four-counter tuple: moved, errors, skipped and duplicates.
- The current dry-run shares the sorter’s classification/conflict planning code but does not expose a structured per-file plan.
- The Analysis view displays summary metrics; there is no structured, searchable per-file preview model or virtualized table.
- Real sorting rechecks destination paths, publishes the recovery journal before file moves, and uses the existing safe move path. A new planner must preserve those execution-time checks; a preview cannot reserve filesystem state.
- The current manual-sort confirmation and existing-journal guard are implemented and covered by lifecycle tests.

### History and Recovery Journal

- The current History/Recovery Journal view reads the selected folder's `sort_log.json`.
- `sort_log.json` remains the Undo source; it is not a global operation archive.
- There is no global append-only History archive in the active source tree.

### Settings and configuration

- Settings currently presents validated configuration values read-only, alongside the appearance selector.
- `core.config_loader.py` already provides `get_config()`, `reload_config()`, validation, and atomic `save_config()` using a temporary file, flush/fsync and `os.replace`.
- The new editor must reuse that persistence contract and must not add a parallel configuration writer.

### Monitoring

- Polling and Watchdog implementations already exist.
- `gui/app.py` chooses the mode from `monitoring.use_watchdog` and uses `poll_interval_ms` for Polling.
- If Watchdog is configured but unavailable, current startup falls back to Polling. The UI does not yet expose a fully explicit requested-mode/active-mode state machine.
- Polling cancellation and Watchdog debounce shutdown already have safety behavior and regression coverage. Any lifecycle changes require tests for queued callbacks, timers and application close.

### Undo and recovery

- Undo validates the complete journal and all journal paths before the first restore mutation.
- Existing destinations are not overwritten; paths are re-resolved before mutation.
- Successful restores update the journal during the pass. Entries identified as planned but not moved are compacted into a deferred journal write; this behavior has an existing regression test.
- Do not assume Undo has no write batching, and do not rewrite its journal protocol without benchmark and fault-injection evidence.

### UI event/thread boundary

- The Application Shell and seven views are already implemented.
- Worker completion uses the thread-safe UI event dispatcher; Tk widget operations remain on the main thread.
- The redesign should extend the existing dispatcher rather than invent a second worker-to-UI mechanism.

## 4. Existing regression coverage relevant to the expansion

The current suite already covers:
- Duplicate quarantine and recovery journal publication.
- No-overwrite behavior, partial-copy cleanup and move failures.
- Cancellation during scan, duplicate checking and file moves.
- Path traversal, absolute paths, symlinks, unsafe destinations and source replacement races.
- Project Protection for Git and creative project folders.
- Undo validation, missing/planned entries, destination conflicts, symlink rechecks and journal recovery.
- Configuration validation, atomic user-settings persistence and preservation of unknown keys.
- UI worker boundaries, event dispatch, progress coalescing, window close, Polling/Watchdog stop behavior, manual-sort confirmation and recovery-journal guard.
- Theme tokens, view registry and version consistency.

New tests should complement this coverage, not duplicate it or weaken existing assertions.

## 5. Documentation drift found

The SmartSorterPro UI/UX skill adapter currently contains an outdated statement in its product/platform section that the modular shell/views are a future architecture and that the GUI is concentrated in `gui/app.py`. That statement conflicts with the current tree, `docs/AI/PROJECT_CONTEXT.md`, `docs/ARCHITECTURE.md` and the implementation report. Correct the adapter before using it as implementation guidance.

The older Phase 0 audit from 2026-12-09 is a historical snapshot and should remain labelled as such; its description of the pre-shell single-screen GUI is not a current-state claim.

## 6. Manual acceptance still outstanding

Not established by the current CI run:
- Owner-machine visual review and resize behavior at 1024, 1280, 1440 and 1920 px.
- Display scaling at 100%, 125%, 150% and 200%.
- Complete keyboard-only workflow, visible focus, dialog focus handling and shortcut context.
- Real Drag & Drop behavior with Unicode, spaces and long paths.
- Long-path behavior of the packaged application on the owner's Windows environment.
- Interactive 1K/5K/20K Analysis table responsiveness, because the table is not implemented yet.
- Manual monitoring mode switching and shutdown acceptance on the owner's desktop.

## 7. Baseline decision

The source baseline is suitable for beginning implementation planning: Windows CI passed all 171 tests and the current packaging/install workflow. Comparing the tested source commit with current HEAD shows only four documentation-file changes; no application source changed after the successful CI run.

Implementation proceeds by the approved plan, one independently reviewable task at a time. Any regression in path safety, Project Protection, journal integrity, Undo or monitor lifecycle is a stop condition, not a trade-off.
