# SmartSorterPro UI/UX Design

This directory is the source of truth for the SmartSorterPro UI UI/UX system, implementation evidence and remaining acceptance gates. It distinguishes implemented interface behavior from backend capabilities that still require separate work.

## Read in this order

1. [Phase 0 baseline audit](./SMARTSORTERPRO_UI_UX_PHASE0_AUDIT_2026-12-09.md)
2. [Unified UI implementation report](./SMARTSORTERPRO_UI_UX_IMPLEMENTATION_REPORT_2026-12-09.md)
3. [UI event dispatcher foundation](./SMARTSORTERPRO_UI_UX_PHASE2_EVENT_DISPATCHER_2026-12-09.md)
4. [Dashboard concept v1 review](./SMARTSORTERPRO_UI_UX_DASHBOARD_CONCEPT_V1.md)
5. [Redesign specification](./SMARTSORTERPRO_UI_UX_REDESIGN_SPEC.md)
6. [Design system](./SMARTSORTERPRO_UI_UX_DESIGN_SYSTEM.md)
7. [Component specification](./SMARTSORTERPRO_UI_UX_COMPONENT_SPEC.md)
8. [Implementation plan](./SMARTSORTERPRO_UI_UX_IMPLEMENTATION_PLAN.md)
9. [Imported UI/UX skill](../../.agents/skills/ui-ux-design/SKILL.md)
10. [SmartSorterPro skill adapter](../../.agents/skills/ui-ux-design/SMARTSORTERPRO-ADAPTER.md)
11. [Skill source and usage](../../.agents/skills/ui-ux-design/SOURCE-AND-USAGE.md)

## Latest follow-up

- [UI/UX expansion baseline — 2026-12-10](./SMARTSORTERPRO_UI_UX_EXPANSION_BASELINE_2026-12-10.md)

- [Operation confirmation and journal guard](./SMARTSORTERPRO_UI_UX_OPERATION_GUARDS_2026-12-10.md)
- [Settings category editor and classifier precedence](./SMARTSORTERPRO_CONFIG_EDITOR_2026-12-10.md)
- [Polling/Watchdog mode selection and lifecycle](./SMARTSORTERPRO_MONITORING_LIFECYCLE_2026-12-10.md)

## Verified baseline

Baseline inspected on `main` at commit `aa557e210fc110a5529be344c09c918a24bc8897`:
- Active application: `SmartSorterPro_v4/`.
- UI toolkit: CustomTkinter.
- At this Phase 0 baseline, the GUI was a single screen concentrated in `SmartSorterPro_v4/gui/app.py`; the Application Shell and seven view modules were introduced in commit `9e090429b6f254474dbd3fb87a0dd26e0de368a8`.
- The legacy `sort_directory()` API returns summary counters; the core `build_sort_plan()` API and AnalysisView now provide a structured per-file preview.
- The current `sort_log.json` remains the folder-local Undo source; a separate global append-only History archive now records aggregate operation metadata.
- design tokens, Application Shell and all eight view modules are implemented in the active GUI. Windows visual/DPI/manual interaction acceptance remains outstanding.
- Core sorting, Undo, path-safety and monitoring modules already contain data-safety behavior that the redesign must preserve.
- The Phase 0 audit is source-level only; no Python or Windows GUI tests were run as part of it.

## Decision status

Dark Graphite and Dashboard concept v1 were approved by the owner and implemented in the active GUI. Windows visual review, keyboard/focus review and DPI checks remain outstanding. The universal skill is imported as supplied; project-specific constraints live in its adapter.
