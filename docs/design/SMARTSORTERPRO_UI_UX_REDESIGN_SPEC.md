# SmartSorterPro — UI/UX Redesign Specification

**Document status:** Owner-approved NEXUS implementation baseline; UI integration committed, manual visual QA pending  
**Product target:** SmartSorterPro v4 → planned 4.3.0 UI direction  
**Platform:** Windows 10/11 desktop  
**UI stack:** Existing Python + CustomTkinter  
**Phase 0 baseline inspected:** main at `aa557e210fc110a5529be344c09c918a24bc8897`; unified UI implementation: `9e090429b6f254474dbd3fb87a0dd26e0de368a8`

## 1. Product goal

Redesign SmartSorterPro as a calm, trustworthy Windows file-organization workspace in which a user can understand a proposed sort, choose whether to proceed, monitor the operation, and recover safely without guessing what the application is doing.

The redesign is presentation and interaction work. The 4.2.0 sorting behavior, file-safety guarantees, configuration compatibility and recovery semantics remain authoritative.

## 2. Primary user journey

1. **Choose a folder** — user sees the selected path and protection status.
2. **Analyze** — run a non-mutating preview and inspect proposed categories, duplicates and warnings.
3. **Decide** — review conflicts and protected items; return to analysis or proceed.
4. **Sort** — start the operation, see truthful progress, cancel only where supported, and receive a clear result.
5. **Recover or inspect** — access Undo/history, understand partial completion and retain the journal where recovery is still required.

Success criteria:
- The first screen communicates the selected workspace, protection and next safe action within three seconds.
- A user can distinguish analysis from real file movement.
- No UI label implies permanent deletion when a duplicate is moved to quarantine.
- A cancellation or failure clearly distinguishes completed, pending and failed work.
- The primary workflow can be completed with keyboard navigation.

## 3. Information architecture

Use seven top-level destinations, within the skill's 5–7 item limit:

| Destination | Primary task | Primary information |
|---|---|---|
| Dashboard | Understand current status and choose the next action | Selected folder, protection, last result, quick status |
| Analysis | Inspect what would happen before mutation | File list, category proposal, duplicate/conflict/warning details |
| Sorting | Run and monitor a real sort | Operation state, confirmed progress, current summary, cancel availability |
| Protection | Understand why a folder or file is protected/skipped | Protection state, detected project markers, skip reasons |
| History | Review prior work and recover safely | Journal summary, restored/pending/conflicting entries |
| Monitoring | Control and inspect automatic monitoring | Polling/watchdog state, watched path, last event/result |
| Settings | Configure supported application preferences | Existing configuration, categories and monitor preferences |

Navigation names are approved and implemented. Each screen is mapped to actual current service capabilities and configuration. A screen must not invent a new backend capability simply to fill its layout.


## 3.1 Verified current-state boundaries

The Phase 0 baseline was a single CustomTkinter window with a folder selector, four summary metrics, Analyze/Sort/Cancel/Undo/Monitoring actions, progress, operation log and System/Dark/Light selector. The unified NEXUS implementation now replaces that single-screen layout with an Application Shell and seven separate views.

Important limits for screen design:
- The current `sort_directory(...)` API returns four counters, not a structured preview-row collection. A full Analysis table requires a separately designed read-only preview model/service. Do not change the core sort/Undo contract as an incidental UI task.
- The current dry-run displays a summary dialog and logger details; it is not a searchable preview table.
- The current folder contains at most one active `sort_log.json` recovery journal. There is no multi-run history archive. The first History view must therefore focus on the selected folder's recovery journal and Undo status. A historical archive is a separate future feature.
- The current Settings view retains the appearance selector and displays a read-only summary of validated configuration. A full config editor is not implemented and must be mapped to existing configuration fields before any future implementation.
- The current monitor implementation has Polling and optional Watchdog modes. They have independent lifecycle mechanics and must not be represented as a single vague "AI monitoring" feature.
- Project Protection currently checks the selected folder, its parents and immediate child directories; it is not recursive.
- The current window starts at 760×600 px with a 700×500 px minimum. New responsive targets are acceptance requirements, not current verified behavior.

The source-level findings and PR reconciliation are recorded in [Phase 0 audit](./SMARTSORTERPRO_UI_UX_PHASE0_AUDIT_2026-12-09.md).

## 4. Screen specification

### 4.1 Dashboard

**Single job:** Tell the user whether the application is ready and what safe next action is available.

Hierarchy:
1. Selected folder and folder-selection action.
2. Dominant next-step action: Analyze.
3. Project Protection status and explanation.
4. Last operation summary: completed/moved/quarantined/errors/partial state as available.
5. Compact secondary status for monitoring and recovery journal.

Rules:
- Do not show fabricated totals, freed disk space or AI confidence.
- Do not present quarantine as deleted files.
- Avoid a grid of many equal-weight cards; one dominant workspace panel and a small number of supporting sections.
- Empty state must explain that no folder is selected and offer one clear action.

### 4.2 Analysis

**Single job:** Let the user inspect the proposed file destinations without changing the filesystem.

Required:
- Explicit "Analysis / preview only" status.
- Search and filters over the already-loaded preview model.
- Dense table with filename, proposed category/destination, file size and relevant status.
- Distinct textual states for protected, duplicate, conflict, unsupported and warning items.
- Summary counts that reconcile with the table.

Rules:
- Analysis is a dry-run and must not move, rename or delete files.
- Filtering/sorting the displayed result must not silently rescan the filesystem.
- Long paths and names must remain inspectable through tooltip/details.
- Empty, loading and failed scan states must provide a clear recovery action.

### 4.3 Sorting

**Single job:** Run a confirmed sort and understand its actual progress and outcome.

Required:
- Selected source folder and operation mode.
- Operation state and progress based only on authoritative worker/service events.
- Counts for planned/completed/quarantined/skipped/errors where available.
- Cancel action only while the service supports cancellation.
- Final outcome distinguishing full success, partial completion, cancellation and failure.

Rules:
- Confirm before starting a mutating operation and state what will happen.
- Cancellation is not rollback. Show the journal/recovery state accurately.
- Never block the UI thread while waiting for sorting.
- Do not enable Undo until the operation/journal state permits it.

### 4.4 Protection

**Single job:** Explain which safety protections are active and why an item is skipped.

Required:
- Project Protection enabled/disabled state from actual configuration.
- Explanation of detected project markers and path-safety conditions where available.
- Readable skip/protection reasons.
- Link to relevant user guidance.

Rules:
- Project Protection remains enabled by default.
- Do not add bypass controls or weaken path validation as a design shortcut.
- Any future opt-out control must preserve explicit warnings, current configuration compatibility and documented owner approval.
- Do not claim recursive protection beyond the existing implementation.

### 4.5 History

**Single job:** Review an operation and safely restore files when permitted.

Required:
- Journal availability/status.
- Operation summary and per-entry states.
- Clear distinction between restored, pending, conflicting and failed entries.
- Undo action only when the journal has passed the existing validation and service rules.

Rules:
- The complete Undo journal must be validated before the first restore mutation.
- Existing destinations are never overwritten.
- Incomplete journals remain available for recovery.
- The UI must not present Undo as a guaranteed all-or-nothing operation if the underlying service reports partial recovery.

### 4.6 Monitoring

**Single job:** Understand and control the application's automatic folder monitoring.

Required:
- Separate states for stopped, starting, running, stopping and failed.
- Watched path and actual monitor type.
- Last event/result when available.
- Clear stop/start feedback.

Rules:
- Polling and watchdog behavior must be represented separately if their capabilities differ.
- Watchdog limitations/experimental status must be labeled honestly.
- Monitoring must respect the shared file-operation lock.
- Closing the application must not leave callbacks, workers or watchers in an unsafe state.

### 4.7 Settings

**Single job:** Change supported preferences without damaging configuration compatibility.

Required:
- Grouped settings with labels, descriptions and validation.
- Clear Save/Cancel behavior for editable settings.
- Saved-state feedback and visible validation errors.
- Category and monitoring settings only where supported by the current config schema.

Rules:
- Preserve unknown configuration keys and existing config migration behavior.
- User settings remain in the existing per-user SmartSorterPro application-data directory.
- Do not change defaults silently during a visual redesign.
- Do not add runtime dependencies for visual effects or controls without approval.

## 5. Architecture direction

Target dependency direction:

```text
Application Shell
  ├── Navigation / Header / Window lifecycle
  └── Views
       └── UI services / adapters / state / event dispatch
            └── Existing application services and core
                 ├── sorter
                 ├── undo
                 ├── path/config safety
                 └── monitoring
```

Rules:
- Views render state and forward user intent; they do not implement file operations.
- Shared UI services translate core/worker events into view state.
- Core modules remain the source of truth for file-operation outcomes.
- Keep worker lifecycle and operation locking out of visual widgets.
- All Tk/CustomTkinter calls execute on the main thread.
- Split the current large GUI module incrementally; no mass rewrite of app.py.

The target module names and directories belong in the implementation plan. They are not descriptions of existing files.

## 6. Operation and monitoring states

Operation state:
- `Idle`
- `Scanning`
- `PreviewReady`
- `Sorting`
- `Cancelling`
- `UndoRunning`
- `Completed`
- `Failed`

Monitoring state is independent:
- `Stopped`
- `Starting`
- `Running`
- `Stopping`
- `Failed`

For each state, implementation must define enabled actions, visible status, expected feedback, journal implications and valid transitions. Derive transitions from the current services/tests, not from visual assumptions.

## 7. Out of scope

This redesign specification does not authorize:
- changing sorting/classification rules;
- changing journal format or Undo behavior;
- changing Project Protection defaults or path-security checks;
- changing quarantine from reversible quarantine to deletion;
- changing monitor concurrency/lifecycle semantics;
- rewriting installer/config persistence;
- introducing a new application framework or runtime dependency;
- editing legacy root/v3 application code;
- marking 4.3.0 released or changing VERSION.

## 8. Acceptance summary

The redesign is acceptable only when:
- every screen has one clear primary task and all required states;
- design tokens are used consistently;
- primary workflow works by mouse and keyboard;
- 20,000-row scenarios remain responsive without one widget per file;
- cancellation, Undo, protection and monitoring retain current safety semantics;
- 1024/1280/1440/1920 widths and 100/125/150/200% display scaling are manually reviewed;
- targeted tests and the required Windows manual UI acceptance are recorded separately;
- screenshots and verification notes reflect the actual implementation, not the mockup.
