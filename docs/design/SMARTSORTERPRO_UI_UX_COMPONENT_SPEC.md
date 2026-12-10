# SmartSorterPro UI/UX — Component Specification

**Status:** Application Shell, navigation, base views, surface cards and metric cards implemented; additional component requirements and manual visual acceptance remain pending.  
**Parent documents:** [Redesign spec](./SMARTSORTERPRO_UI_UX_REDESIGN_SPEC.md), [Design system](./SMARTSORTERPRO_UI_UX_DESIGN_SYSTEM.md).

## 1. Application shell

**Parts:** window frame/content root, left navigation, header, main view host, optional contextual inspector, status/notification area.

**Behavior:**
- One persistent navigation system with seven destinations.
- Selected destination has a visible accent marker and accessible text label.
- Header displays current section, contextual description and only relevant actions.
- Main view owns scrolling; navigation must not scroll away with content.
- Optional inspector is contextual, closable and never required to complete the primary workflow.
- Window close delegates to the existing lifecycle coordinator; shell must not terminate workers directly.

**States:** startup/loading, ready, operation active, shutdown requested, shutdown blocked/awaiting safe lifecycle, fatal startup error.

**Acceptance:** navigation by mouse and keyboard; no clipped controls at target window sizes; close behavior verified during active sorting, Undo and monitoring.

## 2. Navigation item

- Label + one consistent icon; no emoji.
- Default, hover, active, focus and disabled states.
- Tooltips may explain a label but must not be the only way to identify a destination.
- Keyboard activation with Enter/Space; predictable Tab order.
- Active state uses the single accent and non-color cues (e.g. indicator shape/weight).

## 3. Buttons

| Variant | Purpose | Rule |
|---|---|---|
| Primary | One dominant action per screen | Accent fill, dark accessible text |
| Secondary | Important alternative | Neutral surface/border |
| Ghost | Low-priority action | Text/transparent surface, clear hover/focus |

States: default, hover, pressed, focus, disabled, loading, destructive-confirmation context.

Rules:
- 36–40 px target height.
- No size/position change on hover.
- Loading retains the action label or a clear operation label.
- Disable duplicate submissions while the corresponding operation is active.
- Destructive/irreversible-looking actions require clear confirmation; do not offer permanent-delete behavior for quarantine unless separately specified and approved.

## 4. Path selector

**Content:** selected path, browse action, validation/protection status, optional recent path if supported.

**Behavior:**
- Full path remains inspectable.
- Truncation is visual only; tooltip/details reveal the complete path.
- Invalid/unavailable path gets an inline error and safe corrective action.
- Selection does not start analysis or sort automatically.

**Acceptance:** long paths, Unicode, disconnected drives, restricted paths and protected project roots.

## 5. Summary/status panel

**Content:** title, concise status, a small set of authoritative metrics, one next action.

Rules:
- No decorative charts without actionable information.
- Metrics must be derived from service state.
- No fabricated "space saved" or deleted count for quarantined duplicates.
- Status has text and icon in addition to color.
- One primary action at most.

## 6. File table / preview list

**Implemented columns:** file name, category, destination, decision and reason. Full source and destination paths remain available in the selected-row detail panel; do not infer file size or type from presentation text.

**Behavior:**
- Sticky header, sortable columns where deterministic.
- Search/filter operates on the loaded preview model.
- Selection does not mutate filesystem.
- Long names and paths remain accessible.
- Empty state explains why there are no rows.
- Error state retains safe diagnostic detail without leaking private content.
- Row height and density remain readable under DPI scaling.

**Performance contract:**
- Virtualize/viewport-render; do not create one Tk widget per file.
- Keep a model/list of items separate from rendered rows.
- Render visible rows plus a small buffer.
- Batch updates and avoid full re-render for each progress event.
- Test synthetic fixtures up to 20,000 rows.


## 6.1 Preview-model implementation

Implemented in `SmartSorterPro_v4/core/sort_plan.py`. The public `build_sort_plan()` service returns immutable `SortPlan`, `PreviewItem` and `PlanSummary` values. Planning does not create destination folders, quarantine or `sort_log.json`. Real sorting consumes the same plan and revalidates source identity and destination safety before mutation. The legacy `sort_directory()` tuple contract remains unchanged.

`AnalysisView` consumes the plan directly. `VirtualTable` keeps a reusable row-widget pool sized from the viewport plus a small buffer; filtering and sorting operate only on the loaded in-memory snapshot. Synthetic tests cover 20,000 rows and verify the row pool remains viewport-bounded.

## 7. Operation progress panel

**Content:** persistent Application Shell operation name/state, authoritative progress, completed/total where available, concise current status and allowed action. The strip remains visible while navigating between views.

**States:** scanning, sorting, cancelling, completed, partially completed, failed.

Rules:
- Do not invent or smooth progress beyond confirmed service events.
- Use indeterminate progress when total/percentage is not authoritative.
- Cancellation state is visibly different from completion.
- Partial completion shows counts and journal/recovery status where available.
- User can still inspect safe status information while worker is active.

## 8. Confirmation dialog

- One decision per dialog.
- State the source folder and expected effect in plain language.
- Use explicit action label ("Start sorting", not generic "OK").
- Escape closes the dialog without performing the action.
- Focus is contained while open and returns to the invoking control after close.
- Do not use confirmation to replace service-side validation.

## 9. Notification / toast

- Message: what happened.
- Result: what the operation actually did.
- Next step: what the user can safely do.
- Auto-dismiss only simple success notices.
- Persistent/critical notices for partial completion, failure, invalid journal and recovery-required states.
- Never include private file contents or sensitive paths in telemetry/logging.

## 10. Protection and skip reason

- Use readable labels with reason details.
- Distinguish Project Protection from path validation and filesystem errors.
- Do not expose bypass controls as casual convenience.
- Never claim recursive protection beyond the behavior verified in code.
- Explain that protected/unsupported items remain in place.

## 11. History / Undo entry

**Scope boundary:** the current product stores one `sort_log.json` in the selected folder. This component initially presents that recovery journal and its Undo state; it is not a global or multi-run history archive.

- Show journal/operation state and entry state.
- Distinguish ready, restored, pending, conflict, invalid and failed.
- Undo is enabled only when the service allows it.
- Confirm the scope of the restore.
- Existing destination conflicts remain visible and are never silently overwritten.
- Preserve incomplete journal information for recovery.

## 12. Monitoring control

- Separate polling and watchdog status if the two modes differ.
- Display start/stop transitions and error feedback.
- Disable duplicate start/stop commands while transition is in progress.
- Show watched path and last result when known.
- Monitoring does not bypass the shared operation lock.
- Close behavior is verified against worker/callback lifecycle.

## 13. Settings field

- Label above field; do not rely on placeholder-only text.
- Include helper text and inline validation.
- Distinguish unsaved, saved and invalid states.
- Save feedback is explicit.
- Preserve configuration compatibility and unknown keys as current implementation requires.
- Use a confirmation only when changing the setting has a material consequence.

## 14. Shared accessibility rules

- Every control has a visible label or accessible name.
- Color is not the only status indicator.
- Focus is visible.
- Full primary flow works with keyboard only.
- Dialog focus and Escape behavior are deterministic.
- Text contrast is checked for every state.
- Tooltips supplement, never replace, essential labels.
