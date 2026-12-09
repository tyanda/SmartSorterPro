# SmartSorterPro Agent Instructions

These project instructions adapt TYANDA AI Standards to this repository. Central standards are authoritative for shared workflow and safety; this file is the project adapter and defines SmartSorterPro-specific constraints.

## Required reading
1. Read this file and `README.md`.
2. Read `docs/AI/PROJECT_CONTEXT.md`.
3. Read the central standards at `https://github.com/tyanda/TYANDA-AI-STANDARDS`, pinned to revision `d3e41763d18d7d1292a5d6319f5a329133b6a520`: `AGENTS.md`, `SKILL.md`, `standards/GIT-SAFETY.md`, and `standards/WORKFLOW.md`.
4. Read relevant project documentation and tests before touching implementation.
5. If central standards cannot be accessed, state that explicitly. Do not pretend they were loaded or silently substitute another revision.

## Repository and branch policy
- Repository: `tyanda/SmartSorterPro`.
- Owner-designated working branch: `main`.
- Work directly on `main` for this repository unless the owner explicitly changes this decision.
- The central preference for feature branches is superseded here by this explicit project-level owner decision. All other Git Safety requirements remain in force.
- Verify the live branch and HEAD before Git operations. Do not assume a local checkout is current.

## UI/UX design skill
- For UI/UX design, review, redesign, design-system or screen-layout tasks, read `.agents/skills/ui-ux-design/SKILL.md` and `.agents/skills/ui-ux-design/SMARTSORTERPRO-ADAPTER.md`.
- Read `docs/design/README.md` and the specific design specification/system/component/implementation-plan documents relevant to the task.
- The universal skill governs design method; the project adapter resolves it for Windows/CustomTkinter and protects SmartSorterPro behavior. TYANDA engineering/data-safety rules retain priority over visual preferences.
- Do not begin screen implementation before the design direction and required mockup are approved. Treat documented designs as proposals until approval and implementation evidence exist.

## Active product scope
- Active implementation: `SmartSorterPro_v4/`.
- Root-level legacy monolith and v3 sources are historical/legacy; do not modify them unless explicitly requested.
- Python 3.10+; current CI uses Python 3.12; Windows 10/11 is the target platform.
- Keep the existing CustomTkinter application structure and module boundaries.

## Non-negotiable data safety
- Treat user files, source files, project folders, configuration, logs, quarantine contents, and backups as user data.
- Never delete, overwrite, or move user data outside the explicitly requested application operation.
- Preserve `sort_log.json`; do not edit or remove it while an operation is pending or incomplete.
- Preserve Undo semantics: validate the entire journal before the first restore operation; never overwrite an existing destination; retain incomplete journals for recovery.
- Preserve Project Protection and path containment checks. Never weaken traversal, absolute-path, symlink, junction, or Windows reparse-point protections.
- Preserve quarantine behavior. Quarantined duplicates are not equivalent to permanently deleted files.
- Preserve user settings under `%APPDATA%\\SmartSorterPro` during install, update, and uninstall.
- Do not use real user folders for tests. Use isolated temporary directories and synthetic fixtures.
- Do not expose credentials, tokens, private keys, personal paths, or file contents in logs, reports, tests, or commits.

## Implementation rules
- Diagnose before changing. Prefer the smallest complete fix.
- Do not change sorting scope, classification behavior, journal schema, Undo, Project Protection, monitoring lifecycle, or installer data-preservation behavior unless the task explicitly requires it.
- Add regression tests for behavioral changes, especially failure and cancellation paths.
- Do not add runtime dependencies without a documented need and approval.
- Keep v4 as the only active application entry point.
- Distinguish deterministic heuristic classification from ML/LLM: do not describe the current classifier as a trained AI model.

## Git safety
Before operations inspect `git status --short --branch`, `git branch --show-current`, `git diff --stat`, and `git diff`; inspect untracked files when relevant.
- Never discard user changes or stage unrelated files.
- No `git reset --hard`, `git clean`, force push, history rewrite, destructive migration, or bulk deletion without separate explicit approval.
- Review the complete staged diff before committing.
- Do not publish a release or deploy without explicit approval.
- After operations verify branch, HEAD, status, and commit/push result. Never claim an operation succeeded without tool confirmation.

## Verification
- Run targeted tests for the changed area.
- For sorter, Undo, path, config, or data-safety changes, run the relevant safety tests; run the full v4 pytest suite when scope warrants it.
- For packaging/installer changes, use the Windows CI and release smoke-test workflow.
- Documentation-only changes do not require application tests, but do require link, path, branch-policy, and consistency checks.
- Report tests actually run and clearly identify checks not run.

## Completion report
State scope, changed files, branch and commit, commands/tests and their actual results, unverified areas, and remaining risks.
