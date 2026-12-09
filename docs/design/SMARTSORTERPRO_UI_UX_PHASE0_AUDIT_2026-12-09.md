# SmartSorterPro UI/UX — Phase 0 Baseline Audit

**Audit date:** 2026-12-09  
**Mode:** READ-ONLY / GitHub source inspection  
**Repository:** `tyanda/SmartSorterPro`  
**Branch:** `main`  
**Verified HEAD:** `aa557e210fc110a5529be344c09c918a24bc8897`  
**Application version baseline:** 4.2.0  
**Scope:** active GUI, UI lifecycle tests, core service contracts, monitoring, open PR #7 and PR #8.

No application code, runtime dependency, installer, configuration or open PR was changed during this audit. Application tests were not run; this was a source-level GitHub audit.

## 1. Executive result

The current GUI is a single-screen CustomTkinter application, not yet a multi-view workspace. The redesign is therefore a structural UI transformation, not a theme-only update.

Several good foundations already exist and must be reused: a bounded thread-safe log buffer, a 50 ms main-thread UI pump, coalesced progress updates, non-daemon operation workers, operation locks, cancellation signalling and close-time lock checks.

Three constraints must be resolved before the shell and Analysis screen are implemented:

1. Worker completion paths currently call `self.after(...)` from background threads. The redesign must review and centralize this Tkinter boundary; it should not copy the current pattern into new views.
2. The dry-run sorting API returns only a four-counter tuple, not per-file preview records. A detailed Analysis table therefore needs an explicit read-only preview model/service contract.
3. Current Undo compacts journal entries that appear not to have moved. PR #7 proposes preserving the same path state as ambiguous. Because the journal is published as a plan before moving files and has no per-entry completion marker, this behavior requires an engineering decision rather than a blind merge.

The audit did not find a reason to merge PR #7 or PR #8 as-is. Both remain open Draft PRs on a branch based 12 commits behind current main and GitHub reports them as non-mergeable.

## 2. Verified repository baseline

- Main HEAD: `aa557e210fc110a5529be344c09c918a24bc8897`.
- The UI/UX skill and design documentation were added in the parent commit; this audit changes no runtime code.
- Active UI: `SmartSorterPro_v4/gui/app.py`, blob `489e51ce0a292c6626ea9ea9d21af702ee7df0b5`, 750 lines.
- Main GUI class: `SmartSorterApp(ctk.CTk)`.
- Lifecycle tests: `SmartSorterPro_v4/tests/test_gui_lifecycle.py`.
- Operation serialization: `SmartSorterPro_v4/core/operation_lock.py`.
- Sorting API: `SmartSorterPro_v4/core/sorter.py`.
- Undo API: `SmartSorterPro_v4/core/undo.py`.
- Monitor implementations: `SmartSorterPro_v4/monitoring/poll_monitor.py` and `watchdog_monitor.py`.

The repository tree contains no approved current-GUI screenshot baseline. The Dashboard image created during this design pass is a concept only, not an implementation screenshot.

## 3. Current GUI inventory

The existing window is initialized at 760×600 px, resizable, with a 700×500 px minimum.

Current top-to-bottom layout:

1. Header with application name and appearance selector (`System`, `Dark`, `Light`).
2. Folder path entry and Browse button.
3. Four statistics: file count, duplicates, errors and files/second.
4. Five actions: Analyze, Start Sorting, Cancel, Undo, Monitoring.
5. One progress bar.
6. Operation log textbox.
7. Optional Drag & Drop integration through `tkinterdnd2`.

There is no current left navigation, Dashboard view, per-file preview table, dedicated History/Protection/Monitoring/Settings screen or reusable component package. Do not describe planned modules as existing code.

### Existing interaction behavior

- Analysis calls the same sorting worker with `dry_run=True`; the user receives a summary dialog and log output.
- Real sorting runs in a background worker and returns moved/error/skipped/duplicate counters.
- Undo checks for `sort_log.json`, asks for confirmation, and returns restored/error counters.
- Monitoring uses the configured Polling or optional Watchdog implementation.
- The current appearance selector exposes System/Dark/Light. Do not silently remove those modes as part of a dark NEXUS redesign.

## 4. Existing mechanics to preserve

### GUI event delivery

- `TextHandler` uses a lock-protected bounded deque, maximum 1,000 log records.
- `_drain_ui_updates` drains logs and progress on the main thread every 50 ms.
- Progress values are coalesced through a lock so the UI receives the latest value, not every intermediate callback.
- `_start_worker` starts non-daemon workers and restores the UI/lock state when thread startup fails.
- Sorting and Undo are guarded by the GUI sorting lock; the core also serializes filesystem operations through a process-wide lock.
- `_on_close` stops monitor systems, cancels the UI pump, sets the cancellation event and defers window destruction while operation/monitor locks remain held.

### Lifecycle test coverage observed in main

The current lifecycle tests cover:
- waiting for sorting, Polling and Watchdog callback locks before destroy;
- bounded log buffering and dropped-record reporting;
- coalesced progress updates and 50 ms scheduling;
- preventing Polling/Watchdog callbacks from starting after stop;
- reporting actual summary counters/speed;
- Watchdog move events rescanning the watched root;
- logger INFO level configuration.

The source-level test inventory does not establish that cross-thread calls to Tk's `after` are safe during shutdown. Worker completion currently schedules callbacks with `self.after(0, ...)`. This is a high-priority lifecycle boundary to review before moving callbacks into new views. It is a review finding, not a claim that a reproduced crash exists.

### Core service contracts

- `sort_directory(...)` returns `tuple[int, int, int, int]`: moved, errors, skipped, duplicates.
- Dry-run is non-mutating, but the current API does not return a structured list of preview rows.
- Per-file detail is primarily written to the logger.
- The real-sort journal is published before file movement and stores planned source/destination pairs.
- Duplicates are moved into `.SmartSorterPro_Quarantine`, not permanently deleted.
- `undo_sorting(...)` returns restored/error counters and maintains the recovery journal when needed.
- `filesystem_operation()` serializes sorting and Undo, including monitored sorting callbacks.
- Project Protection checks the selected folder, parents and immediate child directories; do not describe it as recursive.
- Polling uses directory metadata snapshots. Watchdog is optional and watches a single directory non-recursively.
- Current monitor configuration defaults to Polling, with a 5,000 ms interval; Watchdog is optional.

## 5. Screen feasibility and data boundaries

| Planned screen | What exists now | Design constraint |
|---|---|---|
| Dashboard | Folder selector, summary metrics, theme selector, monitor toggle | Do not invent last-run or live metrics. Show empty values until an authoritative result exists. |
| Analysis | Dry-run operation, counters and log records | A searchable per-file table requires a separate structured preview model; do not pretend the current tuple is enough. |
| Sorting | Background worker, cancellation event, progress callback and summary | Model explicit states without changing cancellation or journal semantics. |
| Protection | Core project checks and skip logs | First screen should explain current protection; no new bypass control. |
| History | One `sort_log.json` in the selected folder | First scope is the current recovery journal, not an archive of all past runs. |
| Monitoring | Polling and optional Watchdog | Show monitor type, state and actual watched path; do not conflate monitor state with sorting state. |
| Settings | Existing System/Dark/Light selector and configuration files | A dedicated settings editor is new UI. Expose only verified config fields and preserve defaults/unknown keys. |

### Dashboard data rules

- Before a folder is selected or analyzed, show empty/placeholder metrics, not zero as if a scan confirmed an empty folder.
- The current speed value is calculated as top-level regular files found divided by elapsed pass time. It is not necessarily a successful-move throughput metric; the UI label must make the measurement clear.
- Do not display storage "saved" for quarantined duplicates.
- Display Project Protection as enabled by default only when the active configuration supports that state.
- Display Monitoring as stopped unless a monitor is actually running.

### Analysis table dependency

A future Analysis view may require columns such as filename, proposed destination, size and status. The current core API does not provide a row model. Before implementation, define a read-only preview service/model that reuses existing classification/path validation without mutating the filesystem and without changing the public sort/Undo contract. Add isolated tests for preview equivalence against dry-run behavior.

## 6. Design and architecture findings

| Priority | Finding | Required response |
|---|---|---|
| P0 | Worker completion calls Tk `after` from worker threads | Review and route operation events through one main-thread dispatcher before shell refactor. |
| P0 | Undo journal does not record per-entry execution state | Resolve the ambiguous-entry policy against cancellation/20K acceptance before changing History or Undo UX. |
| P1 | No explicit operation state machine; UI uses a lock, flags and widget enable/disable calls | Define operation and monitoring state machines in the UI adapter; views render derived state. |
| P1 | Analysis returns counters, not structured preview rows | Design a read-only preview model before implementing a file table. |
| P1 | Current UI is one large view and has no 20K-row table virtualization | Build an incremental shell and viewport-based table; never create one widget per file. |
| P1 | Current History model is a single folder-local recovery journal | Name and scope the first view honestly; archive history is a separate feature. |
| P1 | Current settings UI is not a full configuration editor | Map every proposed field to the real config schema before designing controls. |
| P2 | Existing controls use emoji glyphs as icons | Replace them with one consistent icon set using a deterministic asset pipeline; no new runtime dependency without approval. |
| P2 | Existing window minimum is 700×500 and no visual baseline screenshot is stored | Review layouts at 1024/1280/1440/1920 and scaling 100/125/150/200%. |
| P2 | Existing statistics use labels that may overstate what a measurement means | Use precise metric names and only authoritative values. |

These priorities are sequencing priorities for the redesign. They do not assert that every listed item is a confirmed production defect.

## 7. PR reconciliation audit

Both PRs are open, Draft and currently reported by GitHub as `mergeable=false`. Both target `main` from base SHA `3ed4dbd040bbbc3676278085648a7f4683e9e306`, which is the common ancestor of the current main and their heads.

### PR #7 — lifecycle, config and Undo hardening

- URL: https://github.com/tyanda/SmartSorterPro/pull/7
- Head: `2ee3ce2e9133f255e7a0ef8e66c52a66679084c1`
- Current main vs PR head: diverged; PR head is 2 commits ahead and 12 commits behind current main.
- Changed files: 12.
- Status: open Draft, non-mergeable.

Already present in current main or superseded by later code:
- Non-daemon GUI operation workers and worker-start failure recovery are already in `gui/app.py`.
- Polling snapshot optimization is already present, with the current implementation carrying additional metadata/reparse-point checks.
- Several media-signature changes have since been implemented in the current classifier in a different/more developed shape.
- The current config routes `.flp` through Music Projects rather than treating it as a generic audio file.

Still worth a separate, current-main review:
- PR validates category, alias and date-category path components in `config_loader.py`; current loader does not perform that early validation, although the sorter validates the final destination path at use time.
- PR adds token-boundary matching for configurable name patterns. Current `ai_classify` and the core sorter's fallback both still contain substring matching; both call sites must be considered in any fix.
- PR changes Undo when the destination is absent but the source still exists: it retains the entry as ambiguous. Current main removes such planned entries and compacts the journal once after the pass.

**Undo conflict requiring explicit decision:** the current journal is published as a complete planned move list before file movement and contains no per-entry completion marker. For a cancelled operation, unexecuted entries naturally have an existing source and absent destination. Current main interprets those as not executed and compacts them, which supported the 20K Cancel → Undo run. PR #7 interprets the same path state as ambiguous and retains it. Neither behavior should be swapped without deciding how true external/manual changes are distinguished from planned-but-unexecuted moves. A future per-entry state/journal evolution would need its own compatibility and recovery analysis.

Recommendation: keep PR #7 open and untouched for now. Rebase/recreate only individually approved changes from current main after targeted tests; do not merge the old branch wholesale.

### PR #8 — audit refresh and classifier/config test coverage

- URL: https://github.com/tyanda/SmartSorterPro/pull/8
- Head: `96d906a4b9c0e36491674205fc37fe7f5dd98fbd`
- Current main vs PR head: diverged; PR head is 11 commits ahead and 12 commits behind current main.
- Changed files: 8.
- Status: open Draft, non-mergeable.

Already present or superseded in current main:
- INFO-level GUI logging is already configured in the current queue-based `TextHandler` implementation.
- File-type-aware date heuristics are present.
- Current media signature handling includes RIFF container parts, TIFF alternatives and ISO-BMFF brand handling.
- Several GUI lifecycle and logging regressions have since been covered in main.

Potentially useful items for selective review:
- Additional classifier/config compatibility regression cases.
- A direct test that INFO messages become visible in the GUI, which should be adapted to the current bounded-buffer/main-thread-drain architecture rather than copying the PR's older TextHandler integration.
- The Russian `музык` semantic pattern proposal is not present in the current Audio_Pro semantic patterns and would need classifier priority/regression review.
- Audit/manual-test documents may contain useful historical evidence but must be reconciled with the newer 4.2.0 and 20K verification reports in current main.

Recommendation: do not merge PR #8 as a whole. Harvest individual tests or a narrowly justified classifier rule only after comparing against current main and running the targeted suite.

## 8. Phase 0 decision log

1. Keep PR #7 open; no merge, rebase, close or push was performed.
2. Keep PR #8 open; no merge, rebase, close or push was performed.
3. Treat current `main` as the only implementation baseline.
4. Preserve current core behavior, journal format, Project Protection, quarantine semantics and configuration compatibility during visual refactoring.
5. Before the application-shell code phase, settle the main-thread event-dispatch boundary and operation/monitor state contract.
6. Before Analysis-table implementation, define a non-mutating structured preview model.
7. Before changing Undo/History behavior, resolve the journal ambiguity described above.
8. First History screen scope is the selected folder's current recovery journal, not a multi-run historical archive.
9. The Dashboard mockup is a visual proposal; no source implementation or runtime test is implied.

## 9. Verification and limitations

Verified by GitHub source inspection:
- live main ref and commit ancestry;
- current GUI and lifecycle test source;
- core sorter/Undo API shape and current monitor code;
- changed-file lists, metadata and key patches for PR #7 and PR #8;
- relative documentation-link integrity for the new UI/UX documentation package in the parent commit.

Not run:
- Python pytest or compileall;
- Windows application launch or GUI interaction;
- visual screenshot comparison against a running build;
- PR branch CI re-execution;
- file-operation/manual acceptance.

The audit is source-level evidence, not a test or release acceptance report.
