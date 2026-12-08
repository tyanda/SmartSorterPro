# PLAN — SPEC-001

## Approach
Use a Central Standards + Project Adapter model. Keep shared rules in the private TYANDA-AI-STANDARDS repository and store only SmartSorterPro-specific constraints and discovery instructions here.

## Target
- Repository: `tyanda/SmartSorterPro`
- Branch: `main`
- Base revision at implementation start: `3ed4dbd040bbbc3676278085648a7f4683e9e306`
- Central standards pin: `d3e41763d18d7d1292a5d6319f5a329133b6a520`

## Planned documentation
1. `AGENTS.md` — project entry point, reading order, branch and safety policy.
2. `.github/copilot-instructions.md` — repository-wide Copilot guidance.
3. `.github/instructions/python.instructions.md` — v4 Python implementation guidance.
4. `.github/instructions/tests.instructions.md` — isolated safety/regression testing.
5. `.github/instructions/documentation.instructions.md` — documentation accuracy and source-of-truth rules.
6. `docs/AI/PROJECT_CONTEXT.md` — compact project map, invariants, standards pin, verification.
7. `specs/001-tyanda-ai-standards-adoption/spec.md` — scope and acceptance criteria.
8. `specs/001-tyanda-ai-standards-adoption/plan.md` — this plan.
9. `specs/001-tyanda-ai-standards-adoption/tasks.md` — execution and acceptance checklist.

## Verification
- Confirm target branch is `main` and base HEAD matches the inspected revision.
- Validate file paths and Markdown links.
- Validate frontmatter and `applyTo` patterns.
- Compare safety statements with README, architecture, development, user guide, release guide, and roadmap.
- Inspect final commit and changed-file list.
- No application tests are required because no runtime code or tests are modified.

## Rollback
If the documentation causes confusion, revert only the adoption commit after inspecting branch history and confirming no dependent work. Do not use reset or force push.
