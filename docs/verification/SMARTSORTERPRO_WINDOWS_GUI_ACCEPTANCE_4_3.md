# SmartSorterPro SmartSorterPro 4.3.0 — Windows GUI Manual Acceptance

**Status:** pending owner-run desktop verification  
**Scope:** Design Tokens, Application Shell, Dashboard and seven views  
**Build baseline:** `main` after UI integration commit `9e090429b6f254474dbd3fb87a0dd26e0de368a8`  
**Purpose:** verify actual desktop rendering and interaction that CI smoke tests cannot establish.

> Run this checklist on a disposable Windows test environment. Do not point sorting, monitoring, Drag & Drop or Undo tests at production folders or the only copy of personal files. This is a manual acceptance record, not a claim that the UI has already passed.

## 1. Test environment

Record before testing:

- [ ] Windows edition and build.
- [ ] Display resolution and Windows display scaling.
- [ ] Python version, if testing source; otherwise confirm packaged EXE/installer build.
- [ ] Git commit SHA and installer/EXE SHA-256.
- [ ] Test date and tester.
- [ ] Confirm test fixture contains disposable files only.

## 2. Launch and shell

- [ ] Application launches without an unhandled exception.
- [ ] Main window title, app identity and page header are legible.
- [ ] Initial window geometry is usable; minimum-size behavior does not clip primary controls.
- [ ] Left navigation remains visible and does not overlap the page content.
- [ ] Selecting each navigation item opens the correct page and updates the page heading.
- [ ] Repeated navigation does not create duplicate views, stale overlays or broken controls.
- [ ] Header, navigation, cards, borders and text use the design token system consistently.
- [ ] No white-on-white, invisible, clipped, overlapping or unexpectedly truncated controls.
- [ ] Resize the window smaller and larger; content remains reachable and does not overlap.
- [ ] Maximize and restore the window; layout remains stable.
- [ ] Close the application while idle; it exits without a Tcl/Tk traceback.

## 3. Visual review by view

### Dashboard

- [ ] Folder path selector and primary Analyze action are visible and understandable.
- [ ] Metric cards show real values and do not display placeholder/fabricated metrics.
- [ ] Project Protection and Monitoring status reflect current application state.
- [ ] Long paths and large metric values do not break card layout.

### Analysis

- [ ] Analysis clearly communicates that the current preview is a summary, not a per-file table.
- [ ] Summary values correspond to the existing dry-run result.
- [ ] Running Analysis does not move, rename, quarantine or modify fixture files.
- [ ] Empty folder and inaccessible folder states are understandable.

### Sorting

- [ ] Start and Cancel controls are visible in their appropriate states.
- [ ] Operation state and progress update while work is running.
- [ ] Log remains readable during activity and does not expand without bound.
- [ ] Controls do not allow an invalid overlapping operation.

### Protection

- [ ] Displayed enabled/disabled state matches the actual `protect_projects` configuration.
- [ ] Displayed protection scope is accurate: selected root, its parents and immediate child directories.
- [ ] The view does not imply recursive protection where none is implemented.

### History / Recovery Journal

- [ ] The view identifies the journal as belonging to the currently selected folder.
- [ ] Missing journal state is handled without a crash.
- [ ] Existing journal entries are readable and correspond to the selected folder's `sort_log.json`.
- [ ] The view does not imply that it is a global archive of every previous run.

### Monitoring

- [ ] Current Polling/Watchdog state and watched path are displayed accurately.
- [ ] Start and Stop actions reflect actual service state.
- [ ] Stop remains available when the watched path disappears or becomes unavailable.
- [ ] Monitoring status remains coherent after switching between views.

### Settings

- [ ] System, Dark and Light appearance choices are visible and selectable.
- [ ] Switching themes updates surfaces, text, borders, cards and navigation without unreadable contrast.
- [ ] Theme selection does not leave stale colors on previously opened views.
- [ ] Read-only configuration summary matches the active configuration.
- [ ] The UI does not imply that configuration fields are editable when they are not.

## 4. Keyboard, focus and accessibility basics

- [ ] Tab navigation reaches interactive controls in a logical order.
- [ ] Focus is visible on buttons, inputs, selectors and navigation controls where supported.
- [ ] Enter/Space activates focused controls where expected.
- [ ] Keyboard focus is not trapped in a hidden or inactive view.
- [ ] Text and control labels remain readable at the selected scaling level.
- [ ] Disabled controls are visually distinguishable from enabled controls.

Record any unsupported keyboard behavior rather than silently marking it as passed.

## 5. DPI and display scaling

Repeat the shell and representative Dashboard/Sorting/Settings checks at each available scale:

- [ ] 100%
- [ ] 125%
- [ ] 150%
- [ ] 200%

At each scale verify:

- [ ] No clipped labels, buttons, cards or navigation items.
- [ ] No unexpected horizontal/vertical overlap.
- [ ] Window can be resized and controls remain reachable.
- [ ] Text remains legible and spacing remains consistent.

If the machine cannot test a scale, record it as **Not tested**, not Passed.

## 6. Drag & Drop and monitor lifecycle

Use a disposable fixture folder and disposable test files only.

- [ ] Drag & Drop accepts a valid folder/path using the supported drop target.
- [ ] Invalid or unsupported dropped input is rejected safely and clearly.
- [ ] Dropping a path does not start sorting without the expected explicit action.
- [ ] Enable Polling, add a disposable file, and confirm it is handled according to the configured interval.
- [ ] Stop Polling and confirm no new polling callback starts.
- [ ] Enable Watchdog if available, add/rename a disposable file and verify expected handling.
- [ ] Stop Watchdog and confirm it no longer reacts to new fixture events.
- [ ] Switch views while monitoring is active; the UI remains responsive.
- [ ] Close the window during monitoring; shutdown completes without Tcl/Tk traceback or orphaned worker.

## 7. Worker/UI responsiveness

- [ ] Start a sufficiently large disposable dry-run; navigation and window repaint remain responsive.
- [ ] Start a disposable sort and cancel it; progress/log updates remain visible.
- [ ] Worker completion is reflected in the UI without requiring manual window resize or view switching.
- [ ] Close during an active operation only according to the app's supported shutdown behavior; verify no deadlock, traceback or orphaned process.
- [ ] Reopen the application after normal shutdown; no stale busy state remains.

## 8. Evidence and result

Record:

- Windows edition/build and tested DPI scales.
- Commit SHA and build artifact SHA-256.
- Each item as **Passed**, **Failed**, **Not applicable** or **Not tested**.
- Screenshots for layout/contrast/clipping failures.
- Relevant application logs and exact reproduction steps.
- Any skipped test and the reason.

**Acceptance rule:** do not mark Windows GUI acceptance complete until all applicable checks pass on a real Windows desktop. Automated CI success is necessary but is not a substitute for this manual review.

## 9. Relationship to existing acceptance

This checklist supplements, and does not replace, [SMARTSORTERPRO_WINDOWS_MANUAL_ACCEPTANCE_4_2.md](SMARTSORTERPRO_WINDOWS_MANUAL_ACCEPTANCE_4_2.md), which covers disposable-fixture sorting, duplicate quarantine, Undo, cancellation/concurrency and installer lifecycle. Run both checklists before release acceptance.
