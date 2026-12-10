# SmartSorterPro — UI/UX Expansion Architecture

**Date:** 2026-12-10  
**Status:** Architecture and implementation plan approved by product owner; implementation in progress  
**Repository:** `tyanda/SmartSorterPro`  
**Target branch:** `main` (owner-designated working branch)  
**Baseline commit:** `da8cdbae138f0a36865f8360594536af83cc565f`  
**Active product:** SmartSorterPro v4, source root `SmartSorterPro_v4/`  
**Platform:** Windows 10/11, Python 3.10+, CustomTkinter

## 1. Purpose

This document defines the architecture and safety contract for the next SmartSorterPro v4 UI/UX expansion. It covers:

1. Structured, non-mutating Analysis preview with a shared planning pipeline.
2. A global operation History archive separate from the recovery journal.
3. A supported Settings editor for categories and classification rules.
4. Safe Polling/Watchdog selection and lifecycle handling.
5. Keyboard navigation and visible focus.
6. Evidence-based Undo performance investigation and Windows acceptance testing.

This is a design document, not evidence that these capabilities are implemented. The implementation plan and code changes are separate approval gates.

## 2. Current verified baseline

Source inspection on `main` at the baseline commit establishes:

- The active GUI is composed from an Application Shell and seven CustomTkinter views.
- `AnalysisView` displays four summary counters. The current `sort_directory(..., dry_run=True)` contract returns counts, not structured per-file preview rows.
- The current History view displays the selected folder's `sort_log.json`; it is not a multi-operation archive.
- `core/config_loader.py` already exposes `get_config()`, `reload_config()`, validation and atomic `save_config()`. The editor must reuse this persistence path rather than introduce another one.
- Polling and Watchdog implementations already exist. Configuration currently selects the mode; the UI needs explicit, safe control and lifecycle feedback.
- Undo validates the complete journal before restoring files, refuses existing destinations, and persists recovery state during the restore process. Performance changes require measurement and crash-recovery evidence.
- The Application Shell and UI event dispatcher are responsible for keeping Tk widget operations on the main thread.

The repository's `AGENTS.md`, `docs/AI/PROJECT_CONTEXT.md`, `docs/ARCHITECTURE.md`, UI/UX skill and SmartSorterPro adapter remain authoritative. If this document conflicts with data-safety rules, the data-safety rules win.

## 3. Design-system constraints

Retain the approved NEXUS / Dark Graphite direction. Do not introduce a new visual identity as part of this work.

| Token | Value / rule |
|---|---|
| Background | `#17181A` |
| Surface | `#1E1F22` |
| Primary text | `#EDEDED` |
| Accent | `#718C9D` |
| Typography | Segoe UI |
| Spacing | 4 px base grid; 8 / 12 / 16 / 24 / 32 px |
| Radius | 6 px controls, 8 px cards, 12 px large panels |
| Interactive states | Default, hover, active, focus, disabled, loading, empty and error |

Semantic status colors remain distinct from the single brand accent and must never be the only indication of state. Existing design tokens are reused.

## 4. Analysis preview architecture

### 4.1 Goal

Analysis must show the same planned classification and destination decisions that the sorter would use, without moving, creating, deleting or renaming user files.

### 4.2 Shared planning contract

Introduce a core planning model, with names subject to implementation review:

- `SortPlan`: immutable result for one analysis/sort planning pass.
- `PreviewItem`: immutable row for one eligible top-level file.
- `PlanSummary`: aggregate counts derived from the rows and planning outcomes.

A preview row should carry only the information needed to explain a decision:

- source filename and source path;
- category / classification result;
- intended destination path, when one exists;
- concise classification reason or rule source, where available;
- duplicate decision (including quarantine destination where applicable);
- outcome classification: planned move, duplicate/quarantine, skipped, or planning error.

The model must not expose file contents or sensitive data in logs. Paths shown in the local UI are user data and must not be copied to telemetry or global history.

### 4.3 One source of truth

The dry-run and real-sort paths must use the same planning rules. Do not implement a second classifier for the preview screen.

The real-sort path must revalidate filesystem state immediately before mutation. A preview is a snapshot, not a reservation: files can change, disappear, become locked, or acquire conflicting destinations after analysis. Existing no-overwrite and path-containment guarantees remain mandatory.

The planner must remain non-mutating. It may inspect metadata and read file bytes only where the existing duplicate/signature logic requires it; it must not create destination folders, quarantine files, or a recovery journal.

### 4.4 UI and performance

- Render a searchable, filterable, sortable table.
- Support at least 20,000 planned rows without creating one Tk widget per file.
- Use viewport-based/virtualized rendering with a bounded row pool.
- Filtering and sorting operate on the loaded plan model and do not rescan the directory.
- Progress and cancellation are visible from the persistent Application Shell while Analysis is running, regardless of the active view.
- Cancellation and partial planning results must be represented honestly; do not label an incomplete plan as complete.
- Summary counters must be derived from the same plan data displayed in the table.

### 4.5 Acceptance criteria

- Analysis does not mutate filesystem state.
- For an unchanged synthetic fixture, preview decisions match the decisions consumed by real sorting, excluding runtime race outcomes explicitly documented by the service.
- Destination conflicts and path-safety checks remain enforced at execution time.
- UI rendering remains responsive on a 20K-row fixture; benchmark thresholds will be set in the implementation plan after baseline measurement.
- Cancellation, scan errors, permission errors and changing files have regression tests.

## 5. Global History archive

### 5.1 Separation from recovery

The global archive is a read-only activity record. It is not a recovery mechanism.

- `sort_log.json` remains the authoritative per-folder Undo journal.
- History records must never be used to perform Undo.
- Archive corruption, absence or write failure must not block sorting, analysis, monitoring or Undo.
- The archive must not change the existing journal schema or journal publication order.

### 5.2 Storage and record format

Proposed location:

`%APPDATA%\\SmartSorterPro\\operation_history.jsonl`

Use append-only JSON Lines with one versioned record per completed operation. The initial record schema should contain:

- `schema_version`;
- stable operation ID;
- completion timestamp in an unambiguous ISO 8601 format;
- operation type: Analysis, Sort or Undo;
- trigger/source: manual or monitoring, where known;
- selected folder path;
- terminal status: completed, cancelled, partially completed or failed;
- counts available from the operation result (moved/restored, duplicates, skipped, errors);
- duration, when measured.

Do not store filenames, file contents, hashes, credentials or per-file paths in this global archive.

A reader must tolerate a malformed or truncated final line and continue to load valid preceding records. Archive write failures must be logged without changing the already-completed file operation result. A single record write should be flushed and synchronized where supported; this does not turn the archive into a transactional source of truth.

### 5.3 UI behavior

- Display newest operations first.
- Provide basic search/filter by operation type, status and folder.
- Show a clear empty state and archive-read error state.
- Make the distinction between History and Recovery Journal explicit.
- No archive entry offers an Undo action.
- Do not add destructive archive clearing or export in this phase unless separately approved.

### 5.4 Open product decision

Retention and rotation policy is intentionally not invented in this design. The implementation plan must recommend a bounded strategy based on expected record size and usage, then mark the exact default for owner approval before implementation. Until then, the archive must not silently delete old records.

### 5.5 Acceptance criteria

- Archive records are written only after an operation reaches a terminal state.
- A failed archive write does not convert a successful sort/Undo into a failed operation.
- Invalid trailing data does not hide earlier valid records.
- History remains independent of `sort_log.json` and Undo.
- Tests cover missing file, malformed line, truncated final line, append failure and mixed operation types.

## 6. Settings: category and classification-rule editor

### 6.1 Scope

Provide a guided editor for supported configuration fields already consumed by v4:

- `extensions`;
- `folder_aliases`;
- `name_patterns`;
- `date_sort_categories`.

The editor may also show the active configuration path and read-only summaries of other supported settings. This phase does not create a general-purpose JSON editor or expose arbitrary internal configuration keys.

### 6.2 Persistence contract

Reuse `core.config_loader.save_config()` and its validation/atomic replacement behavior. Do not create a second configuration file format or persistence service.

The editor must:

1. Load a detached editable copy of the active validated configuration.
2. Validate all edits before saving.
3. Present field-level errors and preserve the current active configuration when validation fails.
4. Save through the existing persistence API.
5. Reload/refresh consumers only after confirmed save success.
6. Preserve unknown forward-compatible configuration keys unless the existing validator explicitly rejects them.

### 6.3 Category consistency

A category is referenced across multiple configuration maps. Create, rename and delete operations must keep these references coherent across `extensions`, `folder_aliases`, `name_patterns` and `date_sort_categories`.

- Rename is a single logical edit across all known references, not a sequence of partially committed writes.
- Delete requires explicit confirmation and a clear description of which rules will be removed.
- Invalid or unsafe category names must be rejected before persistence.
- Built-in category names are stable identifiers because the deterministic semantic/content classifier returns them directly. Built-in categories may have their rules edited, but cannot be renamed or deleted in this phase. User-defined categories may be renamed and deleted.
- The active classifier precedence is: built-in semantic patterns, filename-date heuristics, content signatures, configured filename patterns, then extension lookup. The final extension lookup iterates the configured mapping in insertion order, so the first category containing a matching extension wins.
- The current default configuration has no duplicate extension ownership. The editor rejects cross-category duplicate extensions and exact duplicate filename patterns instead of relying on insertion-order ambiguity.
- Category rename/delete must preserve unknown forward-compatible keys and must not introduce a parallel persistence path.
- Do not silently discard existing user rules.

### 6.4 Acceptance criteria

- Invalid edits cannot replace the active configuration.
- Save failure leaves the prior on-disk configuration intact.
- Category rename/delete tests cover all cross-references.
- Tests cover invalid names, invalid extensions, duplicates, empty values and malformed existing configuration.
- The UI displays the real active config path without exposing unrelated private paths in logs or reports.

## 7. Monitoring mode selection and lifecycle

### 7.1 Goal

Expose Polling and Watchdog as explicit user-selectable modes while reusing the existing monitor implementations.

### 7.2 Lifecycle contract

Model monitoring states separately from file-operation states:

- Stopped;
- Starting;
- Running;
- Stopping;
- Failed.

A mode change while monitoring is active must be serialized:

1. Request stop on the active monitor.
2. Wait for/verify its stop contract, including pending callbacks/timers as applicable.
3. Start the selected monitor.
4. Verify the new monitor is active.
5. If start fails, leave the application in a truthful Failed/Stopped state and present a recoverable error. Automatic rollback to the old mode is allowed only if its lifecycle is proven safe.

Never allow both monitor implementations to run concurrently for the same selected folder. Do not change the shared filesystem-operation lock or monitoring callback semantics without separate evidence and tests.

Watchdog unavailability must be visible and must not silently misrepresent the selected mode. Polling interval remains validated by the existing configuration validator.

### 7.3 Acceptance criteria

- Start/stop/switch/start-failure/app-close races are covered by tests.
- No new callbacks can begin after stop completion according to each monitor's contract.
- UI status matches the actual monitor state, not only the requested configuration.
- The absence of the optional Watchdog dependency is handled explicitly.

## 8. Keyboard accessibility and focus

The primary user workflow must be usable without a mouse:

1. Choose or enter a folder.
2. Run Analysis.
3. Inspect and filter the preview.
4. Confirm and run sorting.
5. Understand progress/cancellation.
6. Open History/Recovery Journal and safely invoke Undo where valid.
7. Edit settings and save or cancel.

Requirements:

- Logical Tab order through navigation, controls, tables and dialogs.
- Visible focus indication for every keyboard-focusable control.
- Enter activates only the unambiguous focused/default action.
- Esc closes transient dialogs; it must not silently cancel a running file operation.
- Native text editing shortcuts must not be intercepted by application-level Undo.
- Ctrl+S is active only in an editable Settings context.
- Ctrl+F focuses the current view's search only where that search exists.
- Ctrl+Z must not steal text-widget undo and must invoke file Undo only in a clearly safe application context.
- Do not advertise shortcuts until implemented and tested.

CustomTkinter/Tk limitations must be documented. Manual Windows keyboard acceptance remains required even if unit tests pass.

## 9. Undo performance and recovery safety

Undo optimization is an investigation, not a pre-approved rewrite.

Benchmark the current behavior with synthetic journals of 1K, 5K and 20K entries. Measure elapsed time, journal bytes written, peak memory where practical, and cancellation/crash recovery behavior.

Any proposed write batching or checkpoint strategy must preserve:

- complete-journal validation before the first restore mutation;
- no-overwrite behavior;
- a durable recoverable journal after each safety-critical state transition;
- correct handling of already-restored, missing and conflicting files;
- the existing journal schema unless a separate migration is explicitly approved.

Do not defer all journal writes until the end of Undo. A performance improvement is acceptable only when fault-injection tests prove that an interrupted restore can resume without data loss or false completion.

## 10. Windows compatibility and manual acceptance

The following are acceptance targets, not claims of current support:

| Area | Test matrix |
|---|---|
| Display scaling | 100%, 125%, 150%, 200% |
| Window widths | 1024, 1280, 1440, 1920 px |
| Directory sizes | 1K, 5K, 20K files |
| Drag & Drop | spaces, Unicode and long paths |
| Keyboard | complete primary workflow and dialogs |
| Monitoring | start, stop, switch, close and failure |
| Undo | complete restore, conflict and interrupted restore |
| Long paths | Windows manifest/policy plus actual packaged EXE behavior |

Do not add extended-path prefixes or alter application manifests based only on the absence of a particular path prefix in source. Establish the actual Windows behavior first.

Cloud CI cannot replace owner-machine visual, DPI, Drag & Drop and accessibility acceptance.

## 11. Global non-negotiable invariants

The implementation must preserve:

1. Only ordinary files at the selected folder's top level are sorted.
2. Project Protection remains enabled by default and is not weakened.
3. Destination paths remain inside the selected root.
4. Traversal, absolute-path, symlink, junction and Windows reparse-point protections remain enforced.
5. The complete Undo journal is validated before the first restore mutation.
6. Existing destinations are never overwritten.
7. Journal publication and recovery semantics remain intact.
8. Duplicate files go to `.SmartSorterPro_Quarantine`; quarantine is not permanent deletion.
9. Sorting, monitoring and Undo remain serialized by the existing operation-lock design.
10. User settings under `%APPDATA%\\SmartSorterPro` survive install, update and uninstall.
11. Tests use isolated temporary directories and synthetic fixtures.
12. Active implementation remains under `SmartSorterPro_v4/`; legacy v3/root monolith are not modified.
13. No runtime dependency is added without a documented need and owner approval.
14. PR #7, #8 and #9 are not modified as part of this work.

## 12. Delivery sequence and gates

Implementation is split into independently reviewable stages:

1. **Baseline/contracts:** inspect current tests, service contracts, UI lifecycle and Windows constraints.
2. **Analysis Preview:** shared planner, immutable preview model, virtualized table, shell-level progress/cancel.
3. **History Archive:** versioned append-only archive and read-only History UI.
4. **Settings Editor:** supported category/rule editing and safe validation/save.
5. **Monitoring + Accessibility:** mode selection, lifecycle tests, keyboard/focus fixes.
6. **Performance + Windows QA:** Undo benchmarks/fault injection, long-path investigation and manual acceptance.

Each stage requires:
- tests written before implementation for behavior changes;
- a demonstrated failing regression test where applicable;
- targeted tests and the full v4 test suite when scope warrants;
- Windows CI for source/build/package verification;
- a review of the complete diff;
- documentation updated at the relevant source of truth;
- a truthful report of unverified Windows-only checks.

Do not change `VERSION` or publish a release as part of these stages without separate approval.

## 13. Explicitly deferred / unresolved

- History archive retention/rotation limit: recommend and approve before implementation.
- Duplicate-extension precedence: inspect the active classifier and codify existing behavior before choosing reject/warn policy.
- Exact benchmark thresholds for 20K preview rendering: establish a measured baseline before setting thresholds.
- Any change to Undo journal schema or checkpoint protocol: out of scope unless evidence proves it necessary and the owner separately approves it.
- Cosmetic changes unrelated to usability, accessibility or measured defects: out of scope.

## 14. Approval record

The product owner approved the architecture scope on 2026-12-10, including the global History archive and category editor. This approval authorizes preparation of the implementation plan; it does not authorize implementation before that plan is reviewed and approved.
