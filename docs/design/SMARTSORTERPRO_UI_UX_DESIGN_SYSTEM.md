# SmartSorterPro UI/UX — Design System

**Status:** Owner-approved and implemented as Python tokens; manual visual QA pending.  
**Direction:** NEXUS / Dark Graphite — restrained, minimal, Windows desktop.

## 1. Visual principles

- Calm, minimal, predictable workspace. Decoration must not compete with the file task.
- One muted brand accent. Neutral surfaces and semantic status colors carry the rest.
- No neon glow, loud gradients, glossy glass, stacked shadows or card-inside-card layouts.
- One dominant content region per screen; secondary status is quieter.
- Border and spacing define structure more than shadow.
- Every visual state must explain the control's state and consequence.

## 2. Color tokens

| Token | Hex | Usage |
|---|---|---|
| `color.bg` | `#17181A` | Main application background |
| `color.surface` | `#1E1F22` | Cards, panels and table body |
| `color.surface.hover` | `#25272B` | Hover/raised surface, sparingly |
| `color.border` | `#383A3E` | Dividers, panel/control boundaries |
| `color.text.primary` | `#EDEDED` | Primary text |
| `color.text.secondary` | `#A4A6A9` | Secondary text |
| `color.text.disabled` | `#777B80` | Disabled text; verify contrast on each surface |
| `color.accent` | `#718C9D` | Single brand accent: primary action and active navigation |
| `color.accent.hover` | `#8099A9` | Accent hover; must preserve contrast |
| `color.success` | `#719782` | Success semantic status, with icon and text |
| `color.warning` | `#B59A68` | Warning semantic status, with icon and text |
| `color.error` | `#B7777B` | Error semantic status, with icon and text |

Semantic success/warning/error are not additional brand accents. Never rely on color alone to communicate a status.

### Contrast requirement

- Body text: minimum 4.5:1.
- Large text: minimum 3:1.
- The implemented accent `#718C9D` against the dark application background `#17181A` is approximately 5.03:1.
- Use dark foreground text `#17181A` on the accent-filled primary button; white text on this accent is not sufficient for normal-size button text.
- Verify hover, disabled, focus and semantic status combinations with a contrast checker before implementation sign-off. Do not assume the proposed palette passes every combination.

## 3. Typography

| Role | Family | Weight | Size |
|---|---|---:|---:|
| Display / page title | Segoe UI | 600 | 24 / 32 px |
| Section title | Segoe UI | 600 | 20 px |
| Body | Segoe UI | 400 | 14 / 16 px |
| Table / dense controls | Segoe UI | 400 | 12 / 14 px |
| Metadata | Segoe UI | 400 | 12 px |

- Segoe UI is the default Windows family. Use one family unless a verified reason requires a second.
- Use only the defined scale: 12 / 14 / 16 / 20 / 24 / 32 px.
- Differentiate hierarchy through size, weight and neutral contrast, not decorative color.
- Do not truncate essential action labels; long file names/paths need a details or tooltip route.

## 4. Spacing and shape

| Token | Value | Usage |
|---|---:|---|
| Base grid | 4 px | Alignment |
| Tight gap | 8 px | Icon/text, table controls |
| Standard gap | 12 / 16 px | Related controls and content |
| Section gap | 24 px | Separate major groups |
| Large gap | 32 px | Major screen sections |
| Control radius | 6 px | Inputs and buttons |
| Card radius | 8 px | Cards and table containers |
| Large panel radius | 12 px | Main content region |
| Border | 1 px | Surface boundaries |

- Use border over shadow.
- Maximum one subtle elevation level.
- No scale-on-hover, no layout shift.
- Desktop content padding baseline: 24 px; adapt at narrower windows without horizontal scrolling.

## 5. Layout and navigation

- Seven top-level destinations maximum, with current location always visible.
- Left navigation + header + central workspace is the implemented Application Shell.
- A right inspector is optional and appears only when contextual detail materially helps.
- Do not force a fixed desktop max-width if the content should use the available window; the skill's 1200–1280 px recommendation is a content measure, not a window cap.
- The layout must be reviewed at 1024, 1280, 1440 and 1920 px.
- At narrower sizes, collapse/condense navigation and reflow supporting panels instead of clipping content.

## 6. Component geometry

| Component | Target size / rule |
|---|---|
| Primary / secondary button | 36–40 px high |
| Text input / select | 36–40 px high |
| Table row | 32–40 px, density tested |
| Icon | 20–24 px visual box, consistent stroke |
| Card | Title + content + at most one primary action |
| Dialog | One task, focused, Escape closes transient dialog |
| Toast | Message + result + next step; auto-hide success only |

Use one icon set. Store source icons as SVG; because Tk/CustomTkinter does not render SVG natively, define a deterministic pre-rendered asset workflow. Do not add runtime dependencies without approval. No emoji icons.

## 7. Interaction states

Every interactive control must specify:

| State | Required behavior |
|---|---|
| Default | Readable label, visible boundary and clear affordance |
| Hover | Subtle surface/accent change, no layout shift |
| Active | Press/selected feedback |
| Focus | Visible focus ring/outline, keyboard reachable |
| Disabled | Disabled appearance and reason where not self-evident |
| Loading | Progress or loading label; no blank dead control |
| Empty | Explain what is missing and provide one useful action |
| Error | Explain what failed and a safe next step |

Also define success/completed and partial/cancelled states where applicable. Destructive actions require confirmation that explains the consequence.

## 8. Window, keyboard and accessibility

- Test window resizing at 1024 / 1280 / 1440 / 1920 px.
- Test DPI scaling at 100 / 125 / 150 / 200%.
- Full primary workflow must be keyboard-accessible.
- Tab order follows visual reading order. Focus is always visible.
- Escape closes transient dialogs; it must not silently cancel file operations.
- Enter confirms only when the current focused control/dialog makes the action unambiguous.
- Ctrl+F focuses the current search.
- Ctrl+S saves only an active editable settings context.
- Ctrl+Z must not steal native undo from text fields; application Undo is available only in a safe, explicit context.
- Do not show a shortcut before it is implemented.
- Dates, numbers, paths and status messages should use user locale where feasible.
- Color is never the only status signal.
- Avoid unnecessary motion and respect reduced-motion intent; no auto-play motion.

## 9. Responsive and visual QA matrix

| Dimension | Required checks |
|---|---|
| Window width | 1024 / 1280 / 1440 / 1920 |
| Windows scaling | 100 / 125 / 150 / 200% |
| Data density | 0 / 1 / 100 / 1,000 / 20,000 files |
| Content | Short and long names, long paths, Unicode, mixed file types |
| States | Default, hover, focus, disabled, loading, empty, error, partial, completed |
| Input | Mouse, keyboard-only, resize during idle and during active operation |

The 20,000-file target must use a virtualized/viewport-based result table. Never instantiate one UI widget for every file.
