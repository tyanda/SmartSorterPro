# SmartSorterPro UI/UX Design

This directory is the source of truth for the planned full UI/UX redesign. It describes the target experience, tokens, component behavior, audit evidence and implementation gates. It does not claim that the planned interface has already been implemented.

## Read in this order

1. [Phase 0 baseline audit](./SMARTSORTERPRO_UI_UX_PHASE0_AUDIT_2026-12-09.md)
2. [Unified NEXUS implementation report](./SMARTSORTERPRO_UI_UX_IMPLEMENTATION_REPORT_2026-12-09.md)
3. [UI event dispatcher foundation](./SMARTSORTERPRO_UI_UX_PHASE2_EVENT_DISPATCHER_2026-12-09.md)
4. [Dashboard concept v1 review](./SMARTSORTERPRO_UI_UX_DASHBOARD_CONCEPT_V1.md)
5. [Redesign specification](./SMARTSORTERPRO_UI_UX_REDESIGN_SPEC.md)
6. [Design system](./SMARTSORTERPRO_UI_UX_DESIGN_SYSTEM.md)
7. [Component specification](./SMARTSORTERPRO_UI_UX_COMPONENT_SPEC.md)
8. [Implementation plan](./SMARTSORTERPRO_UI_UX_IMPLEMENTATION_PLAN.md)
9. [Imported UI/UX skill](../../.agents/skills/ui-ux-design/SKILL.md)
10. [SmartSorterPro skill adapter](../../.agents/skills/ui-ux-design/SMARTSORTERPRO-ADAPTER.md)
11. [Skill source and usage](../../.agents/skills/ui-ux-design/SOURCE-AND-USAGE.md)

## Verified baseline

Baseline inspected on `main` at commit `aa557e210fc110a5529be344c09c918a24bc8897`:
- Active application: `SmartSorterPro_v4/`.
- UI toolkit: CustomTkinter.
- Current GUI is concentrated in `SmartSorterPro_v4/gui/app.py`; the planned shell, views and component packages are not yet present.
- The current analysis API returns summary counters, not a structured per-file preview model.
- The selected folder has a single current recovery journal (`sort_log.json`), not a multi-run history archive.
- NEXUS tokens, Application Shell and seven view modules are implemented in the active GUI; Windows visual/DPI manual acceptance remains a separate check.
- Core sorting, Undo, path-safety and monitoring modules already contain data-safety behavior that the redesign must preserve.
- The Phase 0 audit is source-level only; no Python or Windows GUI tests were run as part of it.

## Decision status

The tokens and Dashboard composition are proposed for owner review. Implementation must not begin until the design direction is approved. The universal skill is imported as supplied; project-specific constraints live in its adapter.
