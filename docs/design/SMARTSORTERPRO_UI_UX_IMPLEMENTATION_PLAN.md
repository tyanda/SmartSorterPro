# SmartSorterPro — UI/UX Redesign Implementation Plan

**Status:** Phased plan; no UI implementation is authorized by this document alone.  
**Target direction:** SmartSorterPro NEXUS / Dark Graphite.  
**Target product milestone:** proposed v4.3.0 UI refresh; do not change VERSION until release criteria are met.  
**Working branch:** owner-designated main, subject to current repository policy and fresh HEAD/status checks.

## Guiding rules

- Follow [TYANDA-AI-STANDARDS](https://github.com/tyanda/TYANDA-AI-STANDARDS/tree/d3e41763d18d7d1292a5d6319f5a329133b6a520), root AGENTS.md and the UI/UX skill.
- Keep 4.2.0 behavior and data-safety invariants intact.
- Small, reviewable stages; no mega-commit or mass rewrite of gui/app.py.
- No runtime dependency without a documented need and owner approval.
- Do not treat a mockup as shipped UI, a CI build as manual UI acceptance, or an unverified feature as implemented.
- PR #7 and PR #8 must be re-audited against the live main before any reconciliation. Do not blindly merge or close either pull request.

## Phase 0 — Baseline and reconciliation

**Goal:** establish the real starting state before designing around assumptions.

Tasks:
- Reconfirm current main HEAD, working tree state and repository instructions immediately before work.
- Re-read active GUI SmartSorterPro_v4/gui/app.py, UI lifecycle tests and relevant core/service boundaries.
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

**Goal:** approve the visual language and UX contract before layout implementation.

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

Exit gate:
- Explicit owner approval of design direction and Dashboard composition.
- No implementation before this gate.

## Phase 2 — UI architecture and application shell

**Goal:** separate the shell from business operations without changing behavior.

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
