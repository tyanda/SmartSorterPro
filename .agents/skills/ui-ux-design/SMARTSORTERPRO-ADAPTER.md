# SmartSorterPro UI/UX Skill Adapter

**Status:** Project-specific implementation rules for the imported `ui-ux-design` skill.  
**Applies to:** SmartSorterPro v4, Windows 10/11, CustomTkinter.  
**Companion skill:** [SKILL.md](./SKILL.md).  
**Design documents:** [docs/design/README.md](../../../docs/design/README.md).

## 1. Authority and precedence

1. TYANDA-AI-STANDARDS remains authoritative for engineering workflow, Git safety, privacy, testing and data safety: [pinned central standards](https://github.com/tyanda/TYANDA-AI-STANDARDS/tree/d3e41763d18d7d1292a5d6319f5a329133b6a520).
2. Repository `AGENTS.md`, `docs/AI/PROJECT_CONTEXT.md` and the active architecture are authoritative for SmartSorterPro behavior.
3. The universal UI/UX skill governs design method and quality.
4. This adapter resolves the skill for the actual SmartSorterPro stack and adds product-specific constraints.
5. The approved project design specification and design-system document govern implementation details. A proposal is not approved merely because it appears in a plan.

If a visual instruction conflicts with file safety, Undo semantics, thread rules or project architecture, preserve the engineering invariant and redesign the interaction around it.

## 2. Product and platform

- Product: Windows desktop file organization workspace.
- Active implementation: `SmartSorterPro_v4/`.
- UI toolkit: existing CustomTkinter application; do not assume that a planned module or component already exists.
- Main user job: inspect what the sorter plans to do, make a safe decision, run or cancel the operation, and understand how to recover it.
- Supported Windows targets: Windows 10/11.
- The current GUI is already modular: `gui/app.py` orchestrates the application; `gui/shell/` provides persistent navigation/header/workspace; `gui/views/` contains the seven active screens; `gui/components/`, `gui/theme/` and `gui/services/` provide reusable UI elements, tokens and main-thread event dispatch. Extend these modules rather than rebuilding the shell or treating them as future architecture.

## 3. Project-specific visual direction

The earlier NEXUS concept used electric cyan and deep violet. That two-accent neon treatment conflicts with the imported skill's one-muted-accent rule. The working direction for the redesign is therefore **NEXUS / Dark Graphite**, with one restrained steel-blue accent.

The following values are a **proposed baseline for visual approval**, not proof of an already implemented theme:

| Token | Value | Purpose |
|---|---|---|
| App background | `#17181A` | Main window canvas |
| Surface | `#1E1F22` | Cards and panels |
| Elevated surface | `#25272B` | Hover/raised surface, used sparingly |
| Border | `#383A3E` | Panel and control boundaries |
| Primary text | `#EDEDED` | Main content |
| Secondary text | `#A4A6A9` | Supporting content |
| Disabled text | `#777B80` | Disabled controls; verify contrast per context |
| Single accent | `#718C9D` | Primary action and active navigation only |
| Success | `#719782` | Semantic status, always paired with text/icon |
| Warning | `#B59A68` | Semantic status, always paired with text/icon |
| Error | `#B7777B` | Semantic status, always paired with text/icon |

Semantic status colors do not become additional brand accents. Do not use cyan and violet as competing accents, loud gradients, glossy glass or decorative neon. The product name NEXUS may remain; the name does not require a neon visual treatment.

Use Segoe UI as the default Windows type family unless visual verification establishes a strong reason for a second family. Follow the shared scale 12 / 14 / 16 / 20 / 24 / 32 px. Use a 4 px base grid and standard gaps 8 / 12 / 16 / 24 / 32 px. Radius system: 6 px controls, 8 px cards, 12 px large panels.

## 4. Product and data-safety invariants

The redesign is presentation-layer work. It must not silently alter:

- sorting scope or classification behavior;
- `sort_log.json` schema, publication order or recovery semantics;
- whole-journal validation before Undo begins;
- no-overwrite behavior for existing destinations;
- Project Protection defaults or path containment checks;
- symlink, junction and Windows reparse-point protections;
- quarantine semantics (quarantine is not permanent deletion);
- monitoring serialization and shared file-operation locking;
- settings persistence under `%APPDATA%\\SmartSorterPro`;
- installer/update/uninstall preservation of user settings.

Never let a view, widget or button directly implement file operations. UI actions must pass through a narrow UI service/adapter into the existing application/core services. Core modules remain the source of truth for operation outcomes.

All Tk/CustomTkinter widget creation and mutation stays on the main UI thread. Worker threads publish immutable events or thread-safe messages; the main thread consumes them. Do not use widget calls from workers.

Never display progress that is invented, extrapolated beyond confirmed work or inconsistent with the operation result. Keep cancellation, partial completion and recovery distinct.

## 5. UI state model

Keep operation state separate from monitoring state.

**Operation states:** `Idle`, `Scanning`, `PreviewReady`, `Sorting`, `Cancelling`, `UndoRunning`, `Completed`, `Failed`.

**Monitoring states:** `Stopped`, `Starting`, `Running`, `Stopping`, `Failed`.

The state model must define:
- which actions are enabled in each state;
- what happens when an operation is already active;
- whether a confirmation is required;
- what is retained after cancellation or failure;
- how the UI represents partial work and pending Undo recovery;
- how monitor shutdown interacts with application close.

Do not infer these rules from button appearance alone. Derive them from the existing services and tests before implementation.

## 6. Large-folder performance

The redesign must preserve a responsive experience for folders containing at least 20,000 files.

- Do not create one Tk widget per file.
- Use a virtualized or viewport-based table/list strategy; render only visible rows and a small buffer.
- Filtering and sorting the visible model must not trigger a fresh filesystem scan unless the user explicitly requests one.
- Batch UI updates; coalesce frequent progress updates.
- Keep logs bounded and avoid rendering the entire operation log at once.
- Search, selection and sorting must not mutate files.
- Measure scan time, render latency, memory and cancellation responsiveness on synthetic fixtures.

These are design and acceptance requirements; they are not claims that current GUI already supports virtualization.

## 7. Windows interaction and accessibility

- Target window widths: 1024, 1280, 1440 and 1920 px; test resizing rather than assuming a fixed-size window.
- Test Windows scaling at 100%, 125%, 150% and 200%.
- Keyboard navigation must cover the primary workflow, all dialogs and tables. Visible focus is mandatory.
- `Enter` confirms only where the focused control and current dialog make that action unambiguous. `Esc` closes/cancels a transient dialog without silently cancelling a file operation.
- `Ctrl+F` focuses the current view's search. `Ctrl+S` saves only an editable settings context. `Ctrl+Z` invokes application Undo only in a safe application context and never steals native text-edit undo.
- Do not advertise shortcuts until they are implemented and tested.
- Use one consistent icon family and no emoji icons. Because Tk does not render SVG directly, keep source icon assets as SVG and define a deterministic pre-rendered asset strategy; do not add a runtime dependency without approval.
- Mica/Acrylic are optional. They must not be a dependency for startup, layout or readability and must not require a new runtime package without approval.

## 8. Required design workflow

For every new or redesigned screen:
1. State the screen's single primary task and user flow.
2. Define its hierarchy and primary action.
3. List all relevant states: default, hover, active, focus, disabled, loading, empty and error; also success/completed where applicable.
4. Specify keyboard behavior and responsive/window-resize behavior.
5. Check contrast, text scaling, truncation and long paths.
6. Review the screen against the global design tokens before implementation.
7. Implement only after the design-system direction is approved.
8. Verify behavior against existing service contracts and tests.

A visual mockup is a proposal until reviewed. Do not describe a mockup as implemented UI.

## 9. Required regression and acceptance coverage

At minimum, preserve or verify:
- startup and normal navigation;
- analysis/dry-run without file mutation;
- sorting success, duplicate quarantine and conflict handling;
- cancellation during a large operation;
- Undo success, conflict and invalid-journal rejection;
- application close while a worker or monitor is active;
- monitor start/stop and shared-operation-lock behavior;
- empty, loading, error, partial-completion and completed states;
- 20,000-file table/render responsiveness;
- keyboard-only path and visible focus;
- window resize and Windows display scaling;
- settings persistence and installer lifecycle.

Use only synthetic data in isolated temporary directories. Run the targeted tests required by repository instructions. Manual Windows UI checks remain separate from CI claims.
