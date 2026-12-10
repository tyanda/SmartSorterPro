# SmartSorterPro UI/UX Expansion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the approved SmartSorterPro v4 UI/UX expansion in independently verifiable stages without weakening file safety, Undo recovery, configuration integrity or Windows compatibility.

**Architecture:** Keep CustomTkinter and the existing Application Shell. Extract one non-mutating planning pipeline shared by Analysis and real sorting; add an append-only metadata-only History service; edit supported settings through the existing atomic config loader; serialize monitoring mode transitions; and add keyboard accessibility. Treat Undo optimization and Windows compatibility as evidence-driven verification work, not permission for speculative rewrites.

**Tech Stack:** Python 3.10+, CustomTkinter/Tk, pytest, existing Polling/Watchdog implementations, existing config loader and UI event dispatcher; Windows 10/11 CI and packaged EXE acceptance.

**Spec:** `docs/superpowers/specs/2026-12-10-smart-sorter-pro-ui-ux-expansion-design.md`

## Global Constraints

- Work on owner-designated branch `main`; verify live branch, HEAD, status and diff before each Git operation.
- Active product source is `SmartSorterPro_v4/`; do not modify the root legacy monolith or `SmartSorterPro_v3/`.
- Preserve top-level-only sorting, Project Protection defaults, path containment, traversal/symlink/junction/reparse-point checks, no-overwrite behavior, quarantine semantics and existing operation-lock serialization.
- Validate the complete Undo journal before the first restore mutation; preserve its schema and recoverability.
- Preserve `sort_log.json` semantics and user settings under `%APPDATA%\\SmartSorterPro`.
- Use isolated temporary directories and synthetic fixtures only.
- Do not add runtime dependencies without a documented need and owner approval.
- Do not modify PR #7, #8 or #9; do not change `VERSION`, publish a release or deploy.
- Keep the approved NEXUS / Dark Graphite tokens: background `#17181A`, surface `#1E1F22`, primary text `#EDEDED`, accent `#718C9D`, Segoe UI, 4 px base spacing grid.
- Keep all Tk widget access on the UI/main thread through the existing event-dispatch pattern.
- Treat Analysis as a snapshot; revalidate filesystem state and destinations immediately before mutation.
- Global History is informational only, never an Undo source; never store filenames, file contents, hashes or per-file paths in it.
- Do not claim Windows DPI, Drag & Drop, keyboard or long-path acceptance from cloud CI alone.

## Review Focus

- **Filesystem changes between preview and execution:** prove the executor revalidates source and destination and never overwrites a new destination.
- **Unsafe filesystem objects and path traversal:** prove preview and execution continue to reject symlinks, junctions, reparse points and paths escaping the selected root.
- **Cancelled or partially completed operations:** prove UI and History show the real terminal status and never label partial work as complete.
- **Configuration rename/delete across multiple maps:** prove no cross-reference is silently orphaned and invalid edits never replace the active file.
- **Monitor shutdown with queued callbacks/timers:** prove a completed stop prevents later callbacks and never permits Polling and Watchdog to overlap.

---

## File Structure and Responsibilities

The implementation should follow existing module boundaries. Add focused services/models rather than placing all behavior in `gui/app.py`.

| Path | Responsibility |
|---|---|
| `SmartSorterPro_v4/core/sort_plan.py` | Immutable `PreviewItem`, `PlanSummary`, `SortPlan` models and non-mutating planning entry point. |
| `SmartSorterPro_v4/core/sorter.py` | Consume the shared plan for dry-run and real execution; retain execution-time safety revalidation. |
| `SmartSorterPro_v4/gui/views/analysis.py` | Search/filter/sort preview table and summary presentation. |
| `SmartSorterPro_v4/gui/components/virtual_table.py` | Bounded-row-pool table widget; no widget-per-file rendering. |
| `SmartSorterPro_v4/gui/shell/application_shell.py` and `gui/app.py` | Persistent progress/cancel presentation and UI event wiring. |
| `SmartSorterPro_v4/core/operation_history.py` | Versioned JSONL record validation, append, read and tolerant recovery. |
| `SmartSorterPro_v4/gui/views/history.py` | Read-only global activity archive, visually distinct from Recovery Journal. |
| `SmartSorterPro_v4/core/config_editor.py` | Pure category/rule editing and cross-reference validation helpers. |
| `SmartSorterPro_v4/gui/views/settings.py` | Guided category/rule editor using existing config persistence. |
| `SmartSorterPro_v4/gui/app.py`, `monitoring/poll_monitor.py`, `monitoring/watchdog_monitor.py` | Serialized monitor lifecycle integration; modify monitor internals only where tests prove required. |
| `SmartSorterPro_v4/gui/theme/` and shared GUI components | Reusable visible-focus and keyboard interaction styling/behavior. |
| `SmartSorterPro_v4/tests/` | Focused regression tests for each service, lifecycle and UI adapter. |
| `docs/design/` | Update implementation evidence and manual acceptance status. |

Do not create a module from this table blindly. First inspect the live tree and existing naming conventions; if an equivalent focused module already exists, extend it rather than duplicating it.

---

### Task 0: Reconfirm baseline and establish test inventory

**Files:**
- Read: `AGENTS.md`, `README.md`, `docs/AI/PROJECT_CONTEXT.md`, `docs/ARCHITECTURE.md`
- Read: pinned TYANDA standards at `d3e41763d18d7d1292a5d6319f5a329133b6a520`
- Read: `.agents/skills/ui-ux-design/SKILL.md`, `.agents/skills/ui-ux-design/SMARTSORTERPRO-ADAPTER.md`, `docs/design/README.md`
- Read: approved spec and this plan
- Test: existing v4 test suite and relevant GUI/core tests

**Interfaces:**
- Produces: a recorded baseline commit, current test inventory, current module paths and known unverified Windows acceptance items.
- No application API changes.

- [x] **Step 1: Verify repository state**
  
  Run from repository root:
  ```powershell
  git status --short --branch
  git branch --show-current
  git rev-parse HEAD
  git diff --stat
  git diff
  ```
  Expected: branch is `main`; record the exact HEAD and any user changes. Do not discard or stage unrelated changes.\n\n  Baseline execution note: the connected GitHub repository confirmed remote `main`; no local checkout was available in this execution environment, so local working-tree status was not asserted.

- [x] **Step 2: Inventory the active v4 tests and source paths**
  
  Run:
  ```powershell
  Get-ChildItem .\SmartSorterPro_v4\tests -Recurse -File
  Get-ChildItem .\SmartSorterPro_v4\core -File
  Get-ChildItem .\SmartSorterPro_v4\gui -Recurse -File
  ```
  Expected: plan paths are reconciled with the actual tree before implementation.

- [x] **Step 3: Run the unmodified v4 test baseline**
  
  Run:
  ```powershell
  Set-Location .\SmartSorterPro_v4
  python -m pytest -q
  ```
  Expected: capture the exact pass/fail/skip summary. If the baseline fails, isolate pre-existing failures before feature work; do not attribute them to later changes.\n\n  Verified by Windows Actions run `48461631712` on source commit `81c906391faf66473d0de952d0a1dc097059c379`: `171 passed in 2.70s`.

- [x] **Step 4: Record baseline**
  
  Create `docs/design/SMARTSORTERPRO_UI_UX_EXPANSION_BASELINE_2026-12-10.md` with the exact commit, test command/result, source/test inventory and outstanding manual Windows checks. Add it to `docs/design/README.md`. Do not claim a visual or accessibility check was performed unless it was.

- [x] **Step 5: Commit the baseline record**
  
  Stage only the new baseline report and design index, then commit:
  ```powershell
  git add docs/design/SMARTSORTERPRO_UI_UX_EXPANSION_BASELINE_2026-12-10.md docs/design/README.md
  git commit -m "docs: record UI UX expansion baseline"
  ```

---

### Task 1: Shared non-mutating sort planner

**Execution record (2026-12-10):** The shared planner and sorter integration are implemented on `main` at source commit `239615447437d26a475c3f53b7af0e2fe355e164`. Windows Actions run `48463527226` completed successfully: **184 passed in 2.77s**, Python compilation passed, EXE and installer builds passed, release artifacts verified, packaged EXE smoke test passed, and install/smoke/uninstall preserved user data. The standalone pre-implementation red phase in Step 2 was not run separately because this session had no local checkout. The first remote CI execution exposed two issues (Project Protection analysis logging and a shared temporary-path assertion); both were corrected. This is a documented TDD-process deviation, not a claim that the red phase was performed.


**Files:**
- Create: `SmartSorterPro_v4/core/sort_plan.py`
- Modify: `SmartSorterPro_v4/core/sorter.py`
- Test: `SmartSorterPro_v4/tests/test_sort_plan.py`
- Test: existing sorter/path/protection tests discovered in Task 0

**Interfaces:**
- Produces immutable `PreviewItem`, `PlanSummary`, and `SortPlan`.
- Produces `build_sort_plan(directory_path: str, *, cancel_flag=None, progress_callback=None) -> SortPlan`.
- `SortPlan` contains the selected root, immutable ordered preview rows, summary, terminal planning status, and planning errors. It must not contain file contents.
- Each `PreviewItem` contains source path/name, category, destination when applicable, concise reason/rule source when available, duplicate/quarantine decision, and outcome (`planned`, `quarantine`, `skipped`, or `error`).
- `PlanSummary` counters are derived from the exact row/outcome collection; do not maintain a second independent counter path.
- Existing public `sort_directory(...)` callers remain compatible unless a narrowly scoped adapter change is required and all callers/tests are updated.

- [x] **Step 1: Write failing planner model and safety tests**
  
  Add tests for:
  - immutable plan and row values;
  - top-level ordinary files only;
  - ignored/system files and Project Protection behavior matching current sorter;
  - categories, destinations, duplicate/quarantine outcomes and skipped/error rows;
  - path traversal, symlink/junction/reparse-point rejection;
  - missing/inaccessible folder and per-file permission failure;
  - cancellation returns an explicitly incomplete/cancelled plan;
  - planner creates no destination directories, quarantine content or `sort_log.json`.
  
  Assert filesystem snapshots (paths and file bytes) are identical before and after planning.

- [ ] **Step 2: Run the new tests and confirm they fail**
  
  Run:
  ```powershell
  python -m pytest tests/test_sort_plan.py -q
  ```
  Expected: FAIL because the planner contract is not implemented.

- [x] **Step 3: Implement immutable plan models and planner**
  
  Implement `PreviewItem`, `PlanSummary`, `SortPlan` and `build_sort_plan(...)` in `core/sort_plan.py`. Reuse the current classifier, duplicate checks, Project Protection, ignore rules and path utilities. Do not copy classifier logic into the GUI.

- [x] **Step 4: Make dry-run and real sorting consume the shared plan**
  
  Refactor `sort_directory(...)` in `core/sorter.py` to build the shared plan. Dry-run returns legacy-compatible counters derived from `PlanSummary`. Real execution consumes planned decisions but revalidates each source and destination immediately before mutation. Preserve no-overwrite, root containment, quarantine and journal publication behavior.

- [x] **Step 5: Run planner and existing safety tests**
  
  Run:
  ```powershell
  python -m pytest tests/test_sort_plan.py -q
  python -m pytest tests -q
  ```
  Expected: all targeted tests and the v4 suite pass; unchanged fixture decisions match between preview and execution plan.

- [x] **Step 6: Commit the shared planning service**
  
  ```powershell
  git add SmartSorterPro_v4/core/sort_plan.py SmartSorterPro_v4/core/sorter.py SmartSorterPro_v4/tests/test_sort_plan.py
  git commit -m "feat(core): add shared non-mutating sort planner"
  ```

---

**Execution record (2026-12-10):** AnalysisView is connected to the immutable `SortPlan`; the viewport-rendered table, in-memory filtering/sorting, row selection/details, persistent shell progress strip, operation IDs, coalesced progress events and cancellation routing are implemented. Windows Actions run `48466403714` completed successfully on main commit `567e1f3fb2a64d43383cf2367afafd9b43febde4`: **211 passed in 2.60s**, compilation passed, EXE/installer build and artifact verification passed, packaged smoke test passed, and install/smoke/uninstall preserved user settings. The synthetic model benchmark measured 1K/5K/20K rows: filter 1.01/4.68/18.24 ms, sort 0.15/0.72/2.78 ms, 1,000 viewport-range calculations 1.06/1.06/1.02 ms; row pool stayed at 21 rows / 126 row widgets. Actual Tk render/scroll timings are deferred to interactive Windows acceptance; `tests/benchmark_virtual_table.py --ui` is available for that run. The separate pre-implementation red phase in Step 2 was not performed as a distinct run; this is a documented TDD-process deviation.

### Task 2: Virtualized Analysis table and shell-level progress

**Files:**
- Create or extend: `SmartSorterPro_v4/gui/components/virtual_table.py`
- Modify: `SmartSorterPro_v4/gui/views/analysis.py`
- Modify: `SmartSorterPro_v4/gui/shell/application_shell.py`
- Modify: `SmartSorterPro_v4/gui/app.py`
- Test: `SmartSorterPro_v4/tests/test_analysis_view.py`
- Test: `SmartSorterPro_v4/tests/test_virtual_table.py`
- Test: `SmartSorterPro_v4/tests/test_gui_lifecycle.py`

**Interfaces:**
- Analysis view consumes a `SortPlan`; it does not call the classifier or rescan on filter/sort.
- Virtual table accepts an immutable row sequence and visible column definitions; it maintains a bounded pool sized to viewport plus a small buffer.
- Shell progress events carry operation ID, current/total progress where known, and cancellable state through the existing UI event dispatcher.
- UI callbacks execute only on the Tk main thread.

- [x] **Step 1: Write failing table and UI adapter tests**
  
  Test stable sorting/filtering without directory rescans; row selection; empty/error/cancelled states; column values; 20K model rendering with bounded widget count; progress visibility while another view is active; cancel action routed to the worker's existing cancellation mechanism.

- [ ] **Step 2: Run targeted tests and confirm failures**
  
  ```powershell
  python -m pytest tests/test_analysis_view.py tests/test_virtual_table.py -q
  ```
  Expected: FAIL for missing virtual table and plan-backed view behavior.

- [x] **Step 3: Implement bounded virtual table**
  
  Render only visible rows plus a fixed buffer. Scrolling rebinds existing row widgets; do not instantiate 20,000 row widgets. Filtering and sorting operate on in-memory plan rows and do not touch the filesystem.

- [x] **Step 4: Connect AnalysisView to SortPlan**
  
  Display source name, category, destination, decision/reason and outcome. Derive counters from the plan summary. Distinguish complete, cancelled, partial and failed analysis.

- [x] **Step 5: Add persistent shell progress and cancellation**
  
  Route worker progress through the existing dispatcher. Keep progress/cancel visible from all views. Do not access Tk widgets from worker threads.

- [x] **Step 6: Benchmark 1K, 5K and 20K synthetic preview rows**
  
  Model filter/sort and viewport-range timings plus bounded row-widget capacity are recorded in CI. Actual Tk render/scroll timings remain part of interactive Windows acceptance; do not infer them from the model benchmark.

- [x] **Step 7: Run targeted and full tests, then commit**
  
  ```powershell
  python -m pytest tests/test_analysis_view.py tests/test_virtual_table.py tests/test_gui_lifecycle.py -q
  python -m pytest tests -q
  git add SmartSorterPro_v4/gui/components/virtual_table.py SmartSorterPro_v4/gui/views/analysis.py SmartSorterPro_v4/gui/shell/application_shell.py SmartSorterPro_v4/gui/app.py SmartSorterPro_v4/tests/test_analysis_view.py SmartSorterPro_v4/tests/test_virtual_table.py SmartSorterPro_v4/tests/test_gui_lifecycle.py
  git commit -m "feat(gui): add virtualized analysis preview"
  ```

---

### Task 3: Global append-only History archive

**Files:**
- Create: `SmartSorterPro_v4/core/operation_history.py`
- Modify: `SmartSorterPro_v4/gui/app.py`
- Modify: `SmartSorterPro_v4/gui/views/history.py`
- Test: `SmartSorterPro_v4/tests/test_operation_history.py`
- Test: `SmartSorterPro_v4/tests/test_history_view.py`

**Interfaces:**
- `HistoryRecord` is a validated versioned metadata record.
- `append_operation_record(record: HistoryRecord, path=None) -> None` appends one JSONL record, flushes and fsyncs where supported; errors are contained/logged and must not change the result of the completed file operation.
- `read_operation_history(path=None) -> list[HistoryRecord]` returns valid records newest-first and tolerates malformed/truncated trailing data while reporting a non-fatal read diagnostic.
- Default path: `%APPDATA%\\SmartSorterPro\\operation_history.jsonl`.
- Record fields: schema version, stable operation ID, ISO 8601 completion timestamp, operation type, trigger when known, selected folder, terminal status, available aggregate counts and duration when measured.
- No filenames, contents, hashes, credentials or per-file paths.

- [ ] **Step 1: Resolve retention policy before implementation**
  
  Recommendation for owner decision: retain at most **10,000 operation records or 365 days, whichever limit is reached first**, using safe rotation that never truncates the active archive in place. This is a proposed policy, not approved behavior. Until explicitly approved, implement append-only storage with no automatic deletion. Do not block this task on speculative storage optimization.

- [ ] **Step 2: Write failing archive tests**
  
  Cover missing file, valid records, mixed Analysis/Sort/Undo records, malformed middle/final line, truncated final line, append failure, directory creation failure, stable IDs, timestamp validation, privacy field allowlist, and proof that archive failures do not propagate into completed operation outcomes.

- [ ] **Step 3: Run tests and confirm failure**
  
  ```powershell
  python -m pytest tests/test_operation_history.py -q
  ```

- [ ] **Step 4: Implement archive service**
  
  Use JSONL, versioned schema validation and a single append per terminal operation. Keep archive error handling isolated from sorting/Undo result handling. Do not reuse or mutate `sort_log.json`.

- [ ] **Step 5: Integrate terminal operation events**
  
  Append records only after Analysis, Sort or Undo reaches a terminal state. Include truthful cancelled/partial/failed statuses and counts actually supplied by the operation result. Monitoring-triggered sorts identify the trigger where known.

- [ ] **Step 6: Implement read-only History UI**
  
  Show newest-first records and filters for operation type, status and folder. Provide empty/error states. Label the Recovery Journal as the per-folder Undo source; History entries must not expose Undo actions.

- [ ] **Step 7: Run targeted and full tests, then commit**
  
  ```powershell
  python -m pytest tests/test_operation_history.py tests/test_history_view.py -q
  python -m pytest tests -q
  git add SmartSorterPro_v4/core/operation_history.py SmartSorterPro_v4/gui/app.py SmartSorterPro_v4/gui/views/history.py SmartSorterPro_v4/tests/test_operation_history.py SmartSorterPro_v4/tests/test_history_view.py
  git commit -m "feat(history): add global operation archive"
  ```

---

### Task 4: Supported Settings category and rule editor

**Execution record (2026-12-10):** The pure config editor, guided Settings UI, characterization/regression tests and implementation notes are committed on `main` at `954100265f777993c877843a1aacfb60dc3d4f21`. Windows Actions run [48475622573](https://github.com/tyanda/SmartSorterPro/actions/runs/48475622573) completed with terminal conclusion **success**: **268 passed in 3.60s**, Python compilation passed, the 1K/5K/20K Analysis model benchmark passed, EXE and installer builds passed, release artifacts verified, packaged EXE smoke test passed, and install/smoke/uninstall preserved user data. The separate pre-implementation red phase was not run; see Step 3 for the documented deviation. Manual visual/focus/DPI review of the Settings screen remains part of Windows acceptance.


**Files:**
- Create: `SmartSorterPro_v4/core/config_editor.py`
- Modify: `SmartSorterPro_v4/gui/views/settings.py`
- Modify only if required: `SmartSorterPro_v4/core/config_loader.py`
- Test: `SmartSorterPro_v4/tests/test_config_editor.py`
- Test: `SmartSorterPro_v4/tests/test_settings_view.py`
- Read before coding: `SmartSorterPro_v4/ai/classifier.py`, config loader, actual config and current config tests.

**Interfaces:**
- Pure editor helpers operate on detached configuration copies; they do not write files.
- Required operations: validate editable fields; add/rename/delete a category while updating references in `extensions`, `folder_aliases`, `name_patterns` and `date_sort_categories`.
- Persistence remains `core.config_loader.save_config()`; do not introduce a parallel writer or JSON schema.
- The GUI displays field-level validation errors and saves only a fully validated copy.

- [x] **Step 1: Inspect actual classifier precedence**
  
  Verified the order: semantic patterns → date heuristics → content signatures → configured filename patterns → extension lookup. Extension lookup is first-match in config mapping insertion order. The current default config has no duplicate extension owners. The editor rejects cross-category duplicate extensions and exact duplicate filename patterns. Built-in category names are protected because the classifier emits them directly and config loading restores default categories; custom categories remain renameable/deletable. Added characterization coverage in `tests/test_config_editor.py`.

- [x] **Step 2: Write pure-helper and classifier-characterization tests**
  
  Cover category add/rename/delete across all four maps; duplicate extension policy based on Step 1; invalid category names; invalid extensions; empty values; duplicate names; preserved unknown keys; no mutation of original config; and malformed existing config behavior.

- [ ] **Step 3: Run tests and confirm failure**
  
  ```powershell
  python -m pytest tests/test_config_editor.py -q
  ```

  Execution note: a separate pre-implementation red-phase run was not available without a local repository checkout. The tests are included in the targeted Windows CI run after implementation; this deviation is not represented as a completed red phase.

- [x] **Step 4: Implement pure config editing helpers**
  
  Implement focused functions in `core/config_editor.py`. Category rename is one in-memory transaction over a detached copy; delete requires an explicit UI confirmation and removes only documented references.

- [x] **Step 5: Connect editor to existing persistence**
  
  Validate before calling `save_config()`. On validation or write failure, preserve the active in-memory configuration and prior on-disk file. Refresh consumers only after confirmed save success. Preserve unknown keys unless the existing validator explicitly rejects them.

- [x] **Step 6: Implement guided Settings UI**
  
  Support only `extensions`, `folder_aliases`, `name_patterns`, and `date_sort_categories`. Do not add a general-purpose JSON editor. Show the real active config path, validation errors, save/cancel and explicit delete confirmation. Built-in category names are read-only; user-defined category names can be changed.

- [x] **Step 7: Run config safety and full tests, then commit**
  
  ```powershell
  python -m pytest tests/test_config_editor.py tests/test_settings_view.py -q
  python -m pytest tests -q
  git add SmartSorterPro_v4/core/config_editor.py SmartSorterPro_v4/core/config_loader.py SmartSorterPro_v4/gui/views/settings.py SmartSorterPro_v4/tests/test_config_editor.py SmartSorterPro_v4/tests/test_settings_view.py
  git commit -m "feat(settings): add safe category editor"
  ```
  Omit `config_loader.py` from staging if no change is required.

---

### Task 5: Polling/Watchdog selection and serialized lifecycle

**Execution record (2026-12-10):** The Monitoring view now persists the requested Polling/Watchdog mode, shows actual lifecycle state, and uses a serialized stop-confirm-start-verify transition. Polling scheduler cancellation remains on the Tk thread; its active callback is drained before another mode starts. Watchdog observer shutdown is confirmed and its callback lock is drained before switching. Watchdog unavailability is visible and does not silently start Polling. Window close waits for monitor transition workers and active callbacks.

Implementation: `48d20c7e8f024257189471c5c71e04e5c6e8dc86`; lifecycle-test follow-up: `afc09f64a73c815354f5af54a0d6937c2bb7cc8b`. Windows Actions run [48477707045](https://github.com/tyanda/SmartSorterPro/actions/runs/48477707045) completed with terminal conclusion **success**: **281 passed in 4.32s**, Python compilation passed, Analysis model benchmark passed, EXE/installer build and artifact verification passed, packaged EXE smoke test passed, and install/smoke/uninstall preserved user data. The separate pre-implementation red phase was not run; see Step 3. Manual UI/DPI/keyboard acceptance remains outstanding.


**Files:**
- Modify: `SmartSorterPro_v4/gui/app.py`
- Modify: `SmartSorterPro_v4/gui/views/monitoring.py`
- Modify only as proven necessary: `SmartSorterPro_v4/monitoring/poll_monitor.py`
- Modify only as proven necessary: `SmartSorterPro_v4/monitoring/watchdog_monitor.py`
- Test: `SmartSorterPro_v4/tests/test_monitoring_lifecycle.py`
- Test: existing `SmartSorterPro_v4/tests/test_gui_lifecycle.py`

**Interfaces:**
- Monitoring UI/controller exposes actual states: `Stopped`, `Starting`, `Running`, `Stopping`, `Failed`.
- Mode setting is `Polling` or `Watchdog`; requested mode and active mode are distinct values.
- One controller serializes stop-confirm-start-verify transitions. Never run both monitors concurrently for the same selected folder.
- Existing operation lock and callback semantics remain unchanged.

- [x] **Step 1: Characterize current monitor contracts**
  
  Inspect PollMonitor scheduler cancellation, Watchdog observer shutdown, debounce timers, callback locks, close handling and current `toggle_monitoring()`. Record what `stop()` guarantees today; do not assume joining/cancellation is synchronous.

- [x] **Step 2: Add monitor lifecycle regression tests**
  
  Covered start failure, stop, active mode switch, Watchdog unavailable, queued Polling callback, pending Watchdog debounce timer, repeated toggle, selected-folder change and app close. Tests assert that a replacement mode is not started until the previous callback lock is released, and that no callback begins after stop completion.

- [ ] **Step 3: Run tests and confirm failure**
  
  ```powershell
  python -m pytest tests/test_monitoring_lifecycle.py tests/test_gui_lifecycle.py -q
  ```

  Execution note: a separate pre-implementation red-phase run was not available without a local repository checkout. The tests were executed in Windows CI after implementation; this deviation is not represented as a completed red phase.

- [x] **Step 4: Implement serialized controller transition**
  
  Reuse existing monitor implementations. Request stop and verify the monitor-specific stop contract before starting the new mode. If startup fails, expose truthful Failed/Stopped state and recoverable error. Do not auto-restart the prior monitor unless tests prove that rollback is safe.

- [x] **Step 5: Connect Monitoring UI and persisted mode**
  
  Expose persisted mode selection and actual state. Show Watchdog unavailable explicitly; do not silently fall back to Polling. Keep poll interval under existing validation.

- [x] **Step 6: Run lifecycle and full tests, then commit**
  
  ```powershell
  python -m pytest tests/test_monitoring_lifecycle.py tests/test_gui_lifecycle.py -q
  python -m pytest tests -q
  git add SmartSorterPro_v4/gui/app.py SmartSorterPro_v4/gui/views/monitoring.py SmartSorterPro_v4/monitoring/poll_monitor.py SmartSorterPro_v4/monitoring/watchdog_monitor.py SmartSorterPro_v4/tests/test_monitoring_lifecycle.py SmartSorterPro_v4/tests/test_gui_lifecycle.py
  git commit -m "feat(monitoring): add safe mode switching"
  ```
  Stage monitor implementation files only if they were changed.

---

### Task 6: Keyboard accessibility and visible focus

**Files:**
- Modify: `SmartSorterPro_v4/gui/app.py`
- Modify: `SmartSorterPro_v4/gui/shell/navigation.py`
- Modify: `SmartSorterPro_v4/gui/shell/header.py`
- Modify: affected views and shared GUI components only
- Modify: `SmartSorterPro_v4/gui/theme/tokens.py` only if a shared focus token is required
- Test: `SmartSorterPro_v4/tests/test_keyboard_accessibility.py`
- Test: focused view/lifecycle tests

**Interfaces:**
- Shared focus styling uses existing theme tokens and provides a visible non-color-only focus indicator.
- Keyboard handlers are scoped by active widget/context; native text editing shortcuts take precedence over application actions.
- Supported shortcuts: Ctrl+S only in editable Settings; Ctrl+F only where a view search exists; Ctrl+Z only when file Undo is safe and focus is not in a text-editing widget. Do not add undocumented global shortcuts.

- [ ] **Step 1: Write failing keyboard routing tests**
  
  Cover logical Tab order, visible focus state, Enter default action, Esc dialog behavior, native text undo, Ctrl+S context, Ctrl+F context, and Ctrl+Z focus/safety guards. Esc must not silently cancel an active file operation.

- [ ] **Step 2: Run tests and confirm failures**
  
  ```powershell
  python -m pytest tests/test_keyboard_accessibility.py -q
  ```

- [ ] **Step 3: Implement scoped key routing and focus states**
  
  Use Tk/CustomTkinter-supported bindings. Avoid broad global bindings that intercept text entry or platform-native editing. Add focus state to every interactive control touched by this work.

- [ ] **Step 4: Test the primary workflow**
  
  Test folder selection → Analysis → preview filtering → confirmed Sort → progress/cancel → History/Recovery Journal → safe Undo → Settings edit/save/cancel without mouse input.

- [ ] **Step 5: Run targeted and full tests, then commit**
  
  ```powershell
  python -m pytest tests/test_keyboard_accessibility.py tests/test_gui_lifecycle.py -q
  python -m pytest tests -q
  git add SmartSorterPro_v4/gui/app.py SmartSorterPro_v4/gui/shell/navigation.py SmartSorterPro_v4/gui/shell/header.py SmartSorterPro_v4/gui/theme/tokens.py SmartSorterPro_v4/tests/test_keyboard_accessibility.py
  git commit -m "feat(gui): improve keyboard accessibility and focus"
  ```

---

### Task 7: Undo performance investigation and recovery fault tests

**Files:**
- Read/modify only with evidence: `SmartSorterPro_v4/core/undo.py`
- Create: `SmartSorterPro_v4/tests/benchmark_undo.py` or a repository-conforming benchmark location discovered in Task 0
- Create or extend: `SmartSorterPro_v4/tests/test_undo_recovery_faults.py`
- Read/modify documentation: `docs/design/`

**Interfaces:**
- Benchmark accepts synthetic journals of 1K, 5K and 20K entries and reports elapsed time, journal bytes written and peak memory where practical.
- Any proposed implementation change must preserve current journal schema and durable recovery after each safety-critical state transition.
- No write batching or checkpoint redesign is authorized by this plan alone.

- [ ] **Step 1: Add reproducible benchmark fixture and baseline**
  
  Generate synthetic files and journals in isolated temporary directories. Record runtime, write count/bytes, memory where available and environment. Do not use real user folders.

- [ ] **Step 2: Add fault-injection tests before considering optimization**
  
  Inject failures after validation, after a restore move, during journal update and during subsequent entries. Verify restart/resume behavior, no-overwrite, complete-journal validation and preservation of incomplete journals.

- [ ] **Step 3: Run current Undo behavior against benchmarks and fault tests**
  
  ```powershell
  python -m pytest tests/test_undo_recovery_faults.py -q
  python <benchmark-script> --entries 1000 5000 20000
  ```
  Expected: publish baseline metrics and recovery results. No code optimization is required if the measured evidence does not justify one.

- [ ] **Step 4: Prepare a separate evidence-based optimization proposal if warranted**
  
  Any proposal must quantify improvement and describe crash windows. If it changes journal protocol or schema, stop and request separate owner approval before coding.

- [ ] **Step 5: If no safe optimization is justified, document the investigation and commit only tests/docs**
  
  If a narrowly scoped optimization is justified and approved, use TDD, preserve every invariant, rerun fault injection and obtain review before commit.

---

### Task 8: Windows acceptance, packaging and final regression

**Files:**
- Update: `docs/design/SMARTSORTERPRO_UI_UX_IMPLEMENTATION_PLAN.md`
- Update: `docs/design/README.md`
- Create/update: `docs/design/SMARTSORTERPRO_UI_UX_WINDOWS_ACCEPTANCE_2026-12.md`
- No installer or manifest changes unless a reproduced defect and separate approval justify them.

**Interfaces:**
- Deliver a signed-off manual acceptance checklist with pass/fail/not-tested per matrix item.
- CI result and owner-machine acceptance are reported separately.

- [ ] **Step 1: Run full v4 test suite**
  
  ```powershell
  Set-Location .\SmartSorterPro_v4
  python -m pytest -q
  ```

- [ ] **Step 2: Run Windows CI and inspect every substantive job**
  
  Confirm tests, compile, EXE build, installer build, packaged EXE smoke, install/uninstall and release artifact checks. Report workflow terminal status, not merely an intermediate successful step.

- [ ] **Step 3: Complete owner-machine visual/DPI matrix**
  
  Test scaling 100%, 125%, 150%, 200% and widths 1024, 1280, 1440, 1920 px. Record clipped controls, layout failures and focus visibility. Fix only reproduced issues.

- [ ] **Step 4: Complete Drag & Drop and long-path matrix**
  
  Test paths with spaces, Unicode and long paths using the packaged EXE. Inspect actual Windows manifest/policy behavior before considering path-prefix or manifest changes.

- [ ] **Step 5: Complete operational acceptance**
  
  Test 1K/5K/20K folders; analysis cancellation; changed/disappeared/locked source files; destination conflicts; monitoring start/stop/switch/close/failure; Undo complete/conflict/interrupted recovery; and the full keyboard-only workflow.

- [ ] **Step 6: Review full diff and update documentation**
  
  Verify no legacy v3/root files, PR #7/#8/#9, VERSION or unrelated files changed. Document CI evidence and every manual test as Pass/Fail/Not tested.

- [ ] **Step 7: Final commit and report**
  
  Commit only approved documentation or fixes with scoped messages. Report branch, final commit, changed files, exact test/CI outcomes, Windows checks not performed and remaining risks. Do not publish a release.

---

## Approval Gates and Non-Goals

1. This plan authorizes planning only. No application code changes begin until the owner approves this plan.
2. The History retention recommendation (**10,000 records or 365 days, whichever comes first**) is not approved by inclusion here. Until explicitly accepted, no automatic retention deletion is implemented.
3. Duplicate-extension handling is based on the verified first-match classifier behavior; the editor rejects cross-category duplicate extensions and exact duplicate filename patterns.
4. Undo optimization is not presumed necessary. Benchmark and fault-injection evidence decide whether a separate proposal is warranted.
5. Windows DPI, Drag & Drop, keyboard and packaged long-path behavior require actual Windows acceptance; CI is not a substitute.
6. No cosmetic expansion outside the approved design, no new runtime dependency, no release/version change, no installer migration, no journal schema change and no PR work are included.
7. Each task is an independent review/commit gate. Stop after a task if its tests reveal an unresolved safety regression; do not proceed by layering more features over it.
