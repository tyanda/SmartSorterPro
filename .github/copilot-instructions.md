# SmartSorterPro Copilot Instructions

Follow repository `AGENTS.md` and `docs/AI/PROJECT_CONTEXT.md` before making changes. The project is governed by TYANDA AI Standards revision `d3e41763d18d7d1292a5d6319f5a329133b6a520`; follow its `AGENTS.md`, `SKILL.md`, `standards/GIT-SAFETY.md`, and `standards/WORKFLOW.md`. If unavailable, disclose the limitation.

## Project decisions
- Work on owner-designated branch `main`; do not create or switch to a feature branch unless the owner changes this decision.
- Active code is only `SmartSorterPro_v4/`. Treat root legacy code and v3 as out of scope unless explicitly requested.
- Preserve current architecture, public behavior, config compatibility, and Windows support.

## Data and filesystem safety
- Never weaken Project Protection, path containment, traversal checks, symlink/reparse-point checks, or Undo journal validation.
- Never overwrite an existing destination or remove original data before successful publication of its destination.
- Preserve `sort_log.json`, quarantine contents, and user settings. Never clean up user data as a side effect of tests, builds, install, or uninstall.
- Use isolated temporary directories for tests. Never test destructive operations against personal folders.
- Do not expose secrets or private user data.

## Engineering
- Python 3.10+; CI currently runs Python 3.12 on Windows.
- Add regression tests for behavior changes, including error and cancellation paths.
- Avoid new runtime dependencies and unrelated refactoring.
- Be accurate: classifier is deterministic/heuristic, not trained ML/LLM.
- Inspect Git status and diff before operations; no destructive Git commands or history rewriting without explicit approval.
- Do not claim tests/builds passed unless they were actually run.

## UI/UX Design
For UI/UX design, review, redesign, design-system and screen-layout tasks, read:
- `.agents/skills/ui-ux-design/SKILL.md`
- `.agents/skills/ui-ux-design/SMARTSORTERPRO-ADAPTER.md`
- `docs/design/README.md` and the relevant documents linked there.

Design system first; do not implement screens before the design direction is approved. The project adapter's Windows/CustomTkinter constraints and the repository's data-safety rules override generic visual suggestions. Never infer that a proposed screen or module already exists.
