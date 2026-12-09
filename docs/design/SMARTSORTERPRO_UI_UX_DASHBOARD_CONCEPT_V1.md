# SmartSorterPro — Dashboard Concept v1

**Status:** Owner-approved visual direction; implemented in the SmartSorterPro UI Dashboard view. Final interactive Windows visual review remains pending.  
**Created:** 2026-12-09  
**Design direction:** Dark Graphite  
**Product baseline:** SmartSorterPro 4.2.0  
**Reference:** generated Dashboard mockup shared in the redesign conversation. The image is a review artifact, not a runtime screenshot or source asset committed to this repository.

## 1. Screen task

Help the user identify the selected working folder, understand the next safe action, and start with a non-mutating analysis.

**Primary flow:** Select folder → Analyze → Review result → Move to the Sorting view for a confirmed operation.

The Dashboard is not a replacement for the Analysis, Sorting or Recovery views.

## 2. Implemented hierarchy

1. **Persistent navigation:** Overview, Analysis, Sorting, Protection, History, Monitoring, Settings.
2. **Page heading:** Dashboard / safe file organization.
3. **Working folder selector:** full path, selected/not-selected status, Browse action.
4. **Primary task area:** explain that analysis is a preview and make Analyze the dominant action.
5. **Summary metrics:** Files, Duplicates, Errors and Speed. Before an authoritative analysis result exists, values remain placeholders.
6. **System status rows:** Project Protection and Automatic Monitoring with text status.

Do not add a fake recent-activity feed. Current application state does not provide a durable multi-operation history.

## 3. Data contract

| UI element | Source of truth | Empty/unavailable presentation |
|---|---|---|
| Selected folder | Current path entry / restored last directory | "Folder not selected" |
| Browse action | Existing folder chooser | Always available while idle |
| Analyze action | Selected path validation + operation state | Disabled until a valid normal folder is selected |
| File count | Current scan/result summary | Em dash until a result exists |
| Duplicates | Actual sorter result | Em dash until a result exists |
| Errors | Actual sorter result | Em dash until a result exists |
| Speed | Current measured pass rate | Em dash until a result exists; label must define the measured rate accurately |
| Project Protection | Actual effective configuration / safety status | Do not show a fixed status if configuration cannot be read |
| Monitoring | `PollMonitor.is_monitoring` / `WatchdogMonitor.is_monitoring` | "Stopped" when neither is active |

Do not use placeholder values that resemble valid zero measurements. Do not show freed disk space for quarantine moves.

## 4. Dashboard state matrix

| State | Folder selector | Analyze | Sorting | Metrics | Feedback |
|---|---|---|---|---|---|
| No folder selected | Enabled | Disabled | Available only after path selection | Placeholders | Prompt to choose a folder |
| Valid folder, not analyzed | Enabled while idle | Enabled | Available from Sorting view with explicit confirmation | Previous result or placeholders | Explain preview is non-mutating |
| Analysis running | Disabled | Disabled | Disabled | Current authoritative progress only | Progress + Cancel |
| Analysis completed | Enabled | Enabled for re-analysis | Enabled from Sorting view | Actual result counters | Preview-ready state; link to Analysis |
| Sorting running | Disabled | Disabled | Disabled | Confirmed progress/result values | Sorting state + Cancel |
| Cancellation requested | Disabled | Disabled | Disabled | Do not mark as completed | "Cancellation requested" until worker confirms finish |
| Completed | Enabled | Enabled | Enabled | Final counters | Distinguish moved, quarantined, skipped and errors |
| Partial / failed | Enabled when worker has finished | Enabled for a new preview if safe | Based on remaining operation state | Actual counters only | Explain retained journal/recovery state |
| Monitoring running | Folder/path locked as current UI behavior requires | Disabled while monitor owns the folder | Disabled while monitor is running | Do not fabricate continuous totals | Show monitor type and watched path |

Operation state and monitoring state remain independent. Their combination controls action availability. Never derive an operation state from button color.

### Sorting-after-analysis policy

The current application permits starting a real sort directly without a prior Analysis run. The Dashboard should make Analysis the recommended primary next action, but this visual hierarchy must not silently impose a new mandatory preflight rule. Requiring a completed Analysis before sorting is a separate product-policy decision.

## 5. Interaction rules

- Folder selection changes the selected path only; it does not start analysis or sorting.
- Analyze is a dry-run and must not mutate the filesystem.
- Filtering/searching an existing preview result must not start a new filesystem scan.
- Real sorting is started from a clearly named action and requires confirmation describing the effect.
- Cancel requests cancellation; it is not Undo and does not imply rollback.
- Undo remains a separate action and is enabled only when the current journal/service state allows it.
- Monitoring state is displayed independently and cannot bypass the shared filesystem-operation lock.
- All visual status changes are driven by confirmed main-thread application events.

## 6. Keyboard and accessibility

- Tab order: navigation → folder selector → Browse → primary action → status/details.
- Visible focus on all controls.
- Enter activates the focused control only when its action is unambiguous.
- Escape closes transient dialogs; it does not silently cancel file operations.
- Long paths remain inspectable when visually truncated.
- The selected state uses shape/weight as well as accent color.
- Status labels include text and an icon; color alone is insufficient.
- Contrast checks for the proposed palette: steel accent `#718C9D` on background `#17181A` = 5.03:1; primary text `#EDEDED` on background = 15.18:1; secondary text `#A4A6A9` on surface `#1E1F22` = 6.75:1. Use `#17181A` foreground on the accent-filled primary button; `#EDEDED` on the accent is only about 3.02:1.

## 7. Post-implementation acceptance gates

- Review the running Windows application at 1024 / 1280 / 1440 / 1920 px.
- Verify Windows scaling at 100 / 125 / 150 / 200%.
- Test keyboard navigation, focus visibility and dialog behavior.
- Confirm that placeholders, Protection and Monitoring labels reflect actual source state.
- Decide separately whether Analysis should ever become a mandatory preflight before sorting. Current implementation keeps Analysis as the recommended next action, not a new backend prerequisite.

The approved mockup remains a visual reference. Final acceptance requires a running application review on Windows.
