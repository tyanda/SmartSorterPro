# SmartSorterPro — UI/UX Redesign Implementation Plan

**Status:** Unified SmartSorterPro UI UI implementation integrated on main; Windows CI passed; manual visual/keyboard/DPI acceptance on the owner's Windows desktop remains outstanding.  
**Target direction:** SmartSorterPro Dark Graphite.  
**Target product milestone:** proposed v4.3.0 UI refresh; do not change VERSION until release criteria are met.  
**Working branch:** owner-designated main, subject to current repository policy and fresh HEAD/status checks.

## Guiding rules

- Follow [TYANDA-AI-STANDARDS](https://github.com/tyanda/TYANDA-AI-STANDARDS/tree/d3e41763d18d7d1292a5d6319f5a329133b6a520), root AGENTS.md and the UI/UX skill.
- Keep 4.2.0 behavior and data-safety invariants intact.
- Keep design tokens, shell, Dashboard and all seven views in one coherent user-facing experience; keep underlying core operations scoped and unchanged.
- No runtime dependency without a documented need and owner approval.
- Do not treat a mockup as shipped UI, a CI build as manual UI acceptance, or an unverified feature as implemented.
- PR #7 and PR #8 remain unreconciled; do not blindly merge or close either.


## Follow-up UI/UX expansion status — 2026-12-10

This dated implementation plan records the initial shell/view baseline. Its earlier note that structured preview rows were unavailable is superseded by the approved expansion plan at `docs/superpowers/plans/2026-12-10-smart-sorter-pro-ui-ux-expansion.md`.

Completed follow-up work:
- Core immutable `SortPlan` and shared planning/execution path.
- AnalysisView with a bounded viewport row pool, in-memory search/sorting and row details.
- Persistent shell-level operation progress and cancellation with coalesced operation-ID events.
- Windows CI: 211 tests passed; EXE/installer, packaged smoke test and install/uninstall checks passed.
- Model benchmark covers 1K/5K/20K rows. Interactive Tk render/scroll and DPI acceptance remain manual Windows checks.

## Unified UI implementation — 2026-12-09

The owner approved Dark Graphite and requested Design Tokens, Application Shell, Dashboard and all seven views as one cohesive implementation.

Implementation scope is recorded in [SMARTSORTERPRO_UI_UX_IMPLEMENTATION_REPORT_2026-12-09.md](./SMARTSORTERPRO_UI_UX_IMPLEMENTATION_REPORT_2026-12-09.md).

The integrated code includes:
- `gui/theme/`: color, typography, spacing/radius/window and aggregate token modules.
- `gui/shell/`: persistent navigation, shared header and workspace host.
- `gui/components/`: neutral surface and metric cards.
- `gui/views/`: Dashboard, Analysis, Sorting, Protection, Recovery Journal, Monitoring and Settings.
- `gui/app.py`: view composition, UI state, and adapters to the existing core services.

Implementation deliberately does not invent a structured preview table, a multi-run history archive or a configuration editor. Those require separate backend/product decisions. The core sorting and Undo APIs remain unchanged.

## Phase 0 audit outcome — 2026-12-09

**Read-only audit pass:** completed and recorded in [SMARTSORTERPRO_UI_UX_PHASE0_AUDIT_2026-12-09.md](./SMARTSORTERPRO_UI_UX_PHASE0_AUDIT_2026-12-09.md).

- Baseline: `main` at `aa557e210fc110a5529be344c09c918a24bc8897`.
- Current single-screen GUI, UI lifecycle, monitor mechanics and core API contracts inventoried.
- PR #7 and PR #8 reviewed against current main; both remain open Draft, diverged and non-mergeable. Neither was modified.
- No application source, runtime dependency or business logic changed.
- No tests were run in this source-only audit.

**Phase 0 / Phase 2 foundation status:**
1. Worker completion delivery has been moved to a main-thread event dispatcher. See [Phase 2 event dispatcher verification](./SMARTSORTERPRO_UI_UX_PHASE2_EVENT_DISPATCHER_2026-12-09.md). Windows CI run #171 passed 147 tests and the complete package/install smoke workflow. The unified UI implementation is separately verified by run #172 with 154 passing tests.
2. The Undo planned-vs-ambiguous journal-entry policy remains unresolved and must not be changed as part of UI work.
3. The non-mutating structured preview model required by the Analysis table remains a separate design/service task.
4. The first History view remains scoped to the current folder-local `sort_log.json`, not a multi-run archive.

Phase 0 source audit is complete. Phase 2 foundation and the unified Application Shell, Dashboard and seven views are integrated on main. Windows CI run #172 passed; owner-machine visual, keyboard/focus and DPI acceptance remain.

## Phase 0 — Baseline and reconciliation

**Goal:** establish the real starting state before designing around assumptions.

Tasks:
- Reconfirm current `main` HEAD, working tree state and repository instructions immediately before work.
- Re-read active GUI `SmartSorterPro_v4/gui/app.py`, UI lifecycle tests and relevant core/service boundaries.
- Inventory current controls, callbacks, operation states, logging/progress dispatch and monitor lifecycle.
- Review current screenshots/manual evidence if provided; otherwise record the absence of a visual baseline.
- Re-audit PR #7 and PR #8: live base/head, changed files, code overlap, CI, manual checks and mergeability.
- Identify safe reuse opportunities and any unresolved architecture/lifecycle work.
- Record a baseline test command/result only if executed; do not rely on historic output as current verification.

Deliverables:
- Verified baseline report or update to this plan.
- Screen/control inventory.
- PR reconciliation decision with explicit no-merge/merge sequence.

Exit gate:
- No unresolved uncertainty about current GUI lifecycle or core service contracts that would make a screen design misleading.

## Phase 1 — Design direction and system approval

**Goal:** approve the visual language and UX contract before layout implementation. **Status: owner-approved and implemented; manual acceptance pending.**

Tasks:
- Review this specification and proposed token set.
- Produce a Dashboard wireframe/mockup and review its hierarchy, spacing and interaction states.
- Resolve contrast and text-on-accent behavior with measured checks.
- Confirm navigation names and one primary task per destination.
- Confirm which features already exist and which are future presentation proposals.
- Approve shell, typography, spacing, status colors, icon strategy and component states.

Deliverables:
- Approved design-system token sheet.
- Dashboard wireframe/mockup.
- Screen-level user-flow/state matrix.

**Dashboard concept v1:** generated, approved and implemented on 2026-12-09. It depicts the no-folder-selected state, disabled Analyze action, empty metrics and current Protection/Monitoring defaults. The reference image remains a concept artifact, not a running application screenshot.

Exit gate:
- Explicit owner approval of design direction and Dashboard composition.
- No implementation before this gate.

## Phase 2 — UI architecture and application shell

**Goal:** separate the shell from business operations without changing behavior.

**Completed foundation substage:** worker result delivery now uses `gui/services/ui_event_dispatcher.py`; worker methods do not call Tkinter `after()` for sorting/Undo completions. Shutdown drains completion events before destroying the root. The implementation and Windows CI evidence are recorded in [the event dispatcher verification](./SMARTSORTERPRO_UI_UX_PHASE2_EVENT_DISPATCHER_2026-12-09.md).

**Unified implementation completed:** the visual Application Shell/navigation and Dashboard are implemented, operation/monitoring status is exposed through the app coordinator, and all seven views are wired. Windows CI run #172 passed. Remaining work is manual Windows visual/DPI/keyboard acceptance and separate backend/product tasks for structured Analysis preview, fuller History and editable Settings.

Potential target structure (subject to code audit):
```text
gui/
  app.py
  shell/
    navigation.py
    header.py
    layout.py
  views/
    dashboard.py
    analysis.py
    sorting.py
    protection.py
    history.py
    monitoring.py
    settings.py
  components/
    buttons.py
    cards.py
    dialogs.py
    file_table.py
    progress.py
    badges.py
    notifications.py
  theme/
    tokens.py
    colors.py
    typography.py
    styles.py
  services/
    ui_adapter.py
```

Tasks:
- Introduce the smallest stable shell boundary.
- Keep UI construction and mutation on the main thread.
- Preserve current callbacks/service contracts through an adapter.
- Keep operation/monitor lifecycle outside visual components.
- Add navigation and resize tests/manual checks.

Exit gate:
- Existing core behavior unchanged and existing lifecycle tests pass.
- Startup, close and navigation smoke checks pass.

## Phase 3 — Shared components

**Goal:** implement reusable components with complete states.

Priority order:
1. Buttons, labels, inputs and focus styles.
2. Path selector and status/summary panel.
3. Confirmation dialog and notifications.
4. File table/viewport virtualization.
5. Progress and operation-state presentation.

Exit gate:
- Component state matrix complete.
- Keyboard/focus checks pass.
- 20,000-row rendering strategy verified with synthetic data.

## Phase 4 — Dashboard and Analysis

**Goal:** deliver the primary safe-entry workflow.

Tasks:
- Dashboard selected-folder, protection and last-operation summaries.
- Empty/loading/error states.
- Analysis dry-run display, filter/search/sort over loaded results.
- Reconciliation of counts and warning states.
- Verify analysis never mutates files.

Exit gate:
- Preview is clearly non-mutating.
- UI metrics match service results.
- Analysis tests and manual flow pass.

## Phase 5 — Sorting

**Goal:** make real sorting transparent and recoverable.

Tasks:
- Confirmation, running, cancelling, completed, partial and failed states.
- Accurate progress and action gating from operation events.
- Cancellation feedback and journal/recovery messaging.
- No UI-thread blocking.

Exit gate:
- Success, cancellation and failure scenarios preserve existing core semantics.
- 20,000-file cancel responsiveness is verified.

## Phase 6 — Protection and History

**Goal:** explain safeguards and expose safe recovery.

Tasks:
- Protection status and readable skip reasons.
- Quarantine is labeled as reversible quarantine, not deletion.
- History and journal state views.
- Undo confirmation, conflicts, partial restoration and invalid-journal feedback.

Exit gate:
- Project Protection defaults and checks remain unchanged.
- Whole-journal validation, no-overwrite and incomplete-journal preservation remain intact.
- Existing safety tests pass; targeted manual scenarios recorded.

## Phase 7 — Monitoring and Settings

**Goal:** expose existing monitor/configuration features without changing their contracts.

Tasks:
- Polling/watchdog states and separate error/transition feedback where needed.
- Safe start/stop/close lifecycle.
- Supported settings and category configuration.
- Validation, save state and compatibility.
- Per-user application settings persistence remains intact.

Exit gate:
- Monitor lock/lifecycle tests pass.
- Settings compatibility and persistence checks pass.
- Unsupported/experimental behavior is labeled honestly.

## Phase 8 — QA, performance and release readiness

**Goal:** prove the redesigned UI is usable, safe and stable on supported Windows systems.

Verification matrix:
- Functional: startup, navigation, analysis, sorting, cancellation, Undo, monitoring, settings.
- Safety: duplicate quarantine, conflicts, path safety, protected projects, invalid journal.
- Performance: 0 / 1 / 100 / 1,000 / 20,000 files; render latency, memory and UI responsiveness.
- Accessibility: keyboard-only workflow, focus, labels, contrast, tooltips and no color-only states.
- Display: window widths 1024 / 1280 / 1440 / 1920 px; scaling 100 / 125 / 150 / 200%.
- Lifecycle: close during sorting, Undo and monitoring.
- Packaging: build/installer, first launch, settings preservation and uninstall checks.

Exit gate:
- Targeted and full test results documented.
- Windows manual GUI acceptance recorded separately from CI.
- No unresolved P0 defects.
- User-approved release decision before version bump/publication.

## Rollback and change control

- Each phase must be independently reviewable and revertible.
- Do not mix docs, theme foundations and core behavior changes into one broad patch.
- Preserve the 4.2.0 baseline until the redesign passes acceptance.
- If a change affects sorter, Undo, path safety, monitoring or configuration behavior, stop the UI-only plan and create a separately scoped engineering change with tests and explicit approval.
