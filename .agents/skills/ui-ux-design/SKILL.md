---
name: ui-ux-design
description: UI/UX design for web, mobile and Windows desktop apps — design system, layout, components, colors, typography, accessibility, review. Use when user asks to design, redesign, improve, review UI/UX, make landing page, dashboard, app screen, choose colors/fonts, build design system, or audit interface. Use for Russian and English requests: дизайн, интерфейс, UI, UX, макет, лендинг, дашборд, дизайн-система, редизайн, улучшить интерфейс.
---

# UI/UX Design — Skill for ChatGPT

Design interfaces that are calm, minimal, predictable. No decoration for decoration's sake. Every element must explain itself: what it is, what happens on click, what state it is in.

## When to use

Use this skill when user asks to:
- design / redesign a screen, app, landing, dashboard
- build or fix a design system
- choose style, colors, fonts, spacing
- review / audit an existing interface
- describe a layout, wireframe, prototype in text or code

Do NOT use for: logo / illustration / poster art, brand naming, marketing copy alone.

## Inputs — ask if missing, max 3 questions

Before designing, clarify only what blocks the decision:
1. **Product + main task:** What does user do here in 1 sentence? Example: "analyzes audio stems, compares mix"
2. **Platform:** Web / Mobile / Windows desktop / all. If not specified — ask.
3. **Audience + constraint:** Who uses it, light/dark, language, existing stack if code is needed.

If user gave a screenshot / description / link — work from it, don't re-ask. If input is vague ("make it beautiful") — propose 1 concrete direction, don't ask 10 questions.

## Workflow — always follow in this order

### Step 1: Analyze task
- Define 1 primary task per screen. Everything else is secondary.
- List user flow in 3-5 steps: Entry → Action → Feedback → Result.
- Define success: user understands in 3 seconds where to look first and what to click.
- Cut: if element doesn't help primary task — remove or hide to second level.

### Step 2: Design System FIRST — before any screen
Never jump to layout without this block. Output it as a table.

**1. Style:** Minimalism. Muted, desaturated colors. Natural look. No loud gradients, no neon, no glossy effects.
**2. Color:** Max 1 accent + neutrals.
- Background: neutral light `#F2F2F0` / dark `#17181A` — pick one as base
- Surface: white / `#1E1F22` with 1px border, not shadow
- Text primary: `#141517` / `#EDEDED`, secondary: `#5A5D61`, disabled: `#9A9D9F`
- Accent: one muted color, e.g. `#4A6B5A` / `#5B6B8C` / `#8A7A5C`. Use only for primary action + active state.
- Success / Warning / Error: muted versions, never pure red/green. Color is never the only signal — add icon + text.
- Contrast: body text min 4.5:1, large text min 3:1.

**3. Typography:** Max 2 families.
- Headings: Inter / Manrope / Segoe UI, 600, tight line-height
- Body: same family, 400, 14-16px desktop, 15-16px mobile
- Scale: 12 / 14 / 16 / 20 / 24 / 32. No random sizes.
- Hierarchy via weight + size + color, not via many colors.

**4. Spacing & Shape:**
- Base grid 4px / 8px. Gaps: 8 / 12 / 16 / 24 / 32.
- Radius: 8px cards, 6px buttons/inputs, 12px large panels. One radius system per project.
- Elevation: 1 level only. Border > shadow. No stacked shadows.
- Container: desktop max-width 1200-1280px, content padding 24px.

**5. States for EVERY interactive element:** Default / Hover / Active / Focus / Disabled / Loading / Empty / Error. If a state is not described — design is incomplete.

### Step 3: Structure & Layout
- **Hierarchy:** 1 dominant block per screen. Secondary blocks visually quieter.
- **Desktop Windows specifics:**
  - App is a long-running workspace, not a page. Left nav or top bar + content + right inspector.
  - Window resizes: layout must not break at 1024px, 1280px, 1440px, 1920px. No horizontal scroll.
  - Keyboard is first-class: Tab order logical, Enter = confirm, Esc = close, Ctrl+S / Ctrl+Z / Ctrl+F respected. Every frequent action has a shortcut, shown in tooltip.
  - Hover exists: tooltips with shortcut hint, cursor changes, preview on hover.
  - Use platform patterns: Mica as base, Acrylic only for transient panels. Respect light / dark / high-contrast themes, don't hardcode colors.
- **Mobile / Web:** 1 column, thumb zone, bottom primary action, content padding 16px, no horizontal scroll at 375px.
- **Navigation:** Max 5-7 top-level items. Current section always visible. Breadcrumb or back for depth >2.
- **Content:** Group related controls. Labels above inputs, not placeholder-only. Help text under field, error under field.

### Step 4: Components & Interaction
Use only these primitives, don't invent new ones without reason:
- Button: Primary (accent, 1 per screen) / Secondary (border) / Ghost (text). Height 36-40px desktop, 44px mobile. `cursor-pointer`, transition 150-250ms, no layout shift on hover.
- Input / Select / Slider / Toggle: label + field + hint + error. Focus ring always visible.
- Card: title + content + 1 action. No card inside card.
- Table / List: dense rows, sticky header, sorting, empty state with action.
- Modal / Drawer: 1 task, Esc closes, focus trapped, background dim, not full-screen on desktop unless needed.
- Toast / Feedback: what happened + what to do next. Auto-hide only for success.
- Icons: SVG only, one set (Lucide / Heroicons), 24px viewBox, same stroke. NO emoji as icons. No random icon sizes.
- Images / Media: alt text, real aspect ratio, no stretched crops.

Interaction rules:
- Every click gives feedback in <200ms (state change / spinner / toast).
- Destructive action: confirm dialog with what will be lost.
- Loading: skeleton or progress, not blank screen.
- Empty state: explain why empty + 1 button to fix it.

### Step 5: Accessibility & Final Check
- Keyboard-only flow possible for whole task.
- Focus visible everywhere.
- Text not in image alone.
- `prefers-reduced-motion` — no auto-play animation, no parallax.
- Language, date, numbers — locale-aware.

## Output format — always this structure

ChatGPT must output in the language user writes in (Russian if user writes in Russian).

1. **Задача в 1 предложении** — what screen does, for whom.
2. **Дизайн-система** — table: Color / Typography / Spacing / Radius / States.
3. **Структура экрана** — top-down list: Header / Nav / Main / Side / Footer, what is where and why.
4. **Компоненты** — for each block: component, content, states, interaction.
5. **Поведение** — keyboard, hover, responsive / window resize, empty / error / loading.
6. **Чек-лист перед сдачей** — see below.
7. **If code requested:** output only after design-system is approved. Default: HTML + Tailwind single file, or React if user named stack. No emoji icons, no invented logos.

If user asked only for review — output: What works / What breaks / Priority fixes (P0/P1/P2) / Proposed change for each P0.

## Iron Laws — never break

1. Design system BEFORE screen.
2. One accent, one radius system, max 2 fonts.
3. No emoji as icons. No scale-on-hover that moves layout.
4. Light mode: text `#141517` minimum, borders visible, glass `bg-white/80+`, never `bg-white/10`.
5. No content hidden behind fixed navbar. Fixed elements have spacing from edges.
6. No new component if existing one fits.
7. Explicit user instruction > skill guideline. If user asks bright / loud — do it, but warn about contrast in 1 line.

## Pre-delivery Checklist

Visual:
- [ ] No emoji icons, one icon set, one radius system
- [ ] Contrast 4.5:1 for body, borders visible in light and dark
- [ ] Hover does not shift layout, transition 150-300ms

Interaction:
- [ ] All clickable have cursor-pointer + hover + focus
- [ ] Keyboard path for main task, Esc closes dialogs
- [ ] Empty / Loading / Error states described

Layout:
- [ ] Responsive: 375 / 768 / 1024 / 1440 / 1920, no horizontal scroll
- [ ] Desktop: window resize safe, content not hidden behind fixed bars

Accessibility:
- [ ] Labels on all inputs, alt on images, color not only indicator
- [ ] Reduced motion respected
