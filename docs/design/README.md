# SmartSorterPro UI/UX Design

This directory is the source of truth for the planned full UI/UX redesign. It describes the target experience, tokens, component behavior and implementation gates. It does not claim that the planned interface has already been implemented.

## Read in this order

1. [Redesign specification](./SMARTSORTERPRO_UI_UX_REDESIGN_SPEC.md)
2. [Design system](./SMARTSORTERPRO_UI_UX_DESIGN_SYSTEM.md)
3. [Component specification](./SMARTSORTERPRO_UI_UX_COMPONENT_SPEC.md)
4. [Implementation plan](./SMARTSORTERPRO_UI_UX_IMPLEMENTATION_PLAN.md)
5. [Imported UI/UX skill](../../.agents/skills/ui-ux-design/SKILL.md)
6. [SmartSorterPro skill adapter](../../.agents/skills/ui-ux-design/SMARTSORTERPRO-ADAPTER.md)
7. [Skill source and usage](../../.agents/skills/ui-ux-design/SOURCE-AND-USAGE.md)

## Verified baseline

At repository main HEAD `807f566946bf15e5fa13e689bc8fb149a5cd1941`:
- Active application: `SmartSorterPro_v4/`.
- UI toolkit: CustomTkinter.
- Current GUI is concentrated in `SmartSorterPro_v4/gui/app.py`; the planned shell, views and component packages are not yet present.
- Core sorting, Undo, path-safety and monitoring modules already contain data-safety behavior that the redesign must preserve.
- This documentation package does not change application code or runtime dependencies.

## Decision status

The tokens are a proposed baseline for owner review. Implementation must not begin until the design direction is approved. The universal skill is imported as supplied; project-specific constraints live in its adapter.
