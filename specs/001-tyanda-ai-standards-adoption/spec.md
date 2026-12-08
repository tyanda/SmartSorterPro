# SPEC-001: TYANDA AI Standards Adoption for SmartSorterPro

- Status: Approved for documentation-only integration
- Repository: `tyanda/SmartSorterPro`
- Target branch: `main` (owner-designated)
- Central standards revision: `d3e41763d18d7d1292a5d6319f5a329133b6a520`

## 1. Problem
SmartSorterPro has project documentation and safety practices but lacks a consistent AI-agent entry point, Copilot repository instructions, path-specific guidance, and an explicit link to the pinned TYANDA standards.

## 2. Goal
Adopt the central TYANDA workflow and safety standards through a small project adapter, preserving SmartSorterPro's Python architecture and filesystem-safety invariants.

## 3. Scope
- Add root `AGENTS.md`.
- Add `.github/copilot-instructions.md`.
- Add path-specific Python, tests, and Markdown instructions.
- Add `docs/AI/PROJECT_CONTEXT.md`.
- Record this adoption as SPEC/PLAN/TASKS.
- Pin the central standards revision and state the project branch policy.

## 4. Non-goals
- No changes to application Python code, tests, configuration, dependencies, packaging, installer, or CI.
- No changes to sorting/classification behavior, Undo journal schema, Project Protection, path validation, quarantine, monitoring, or GUI.
- No migration of legacy v3 or root monolith.
- No automatic synchronization or copying of the private standards repository.
- No release, deployment, or user-data operation.

## 5. Project decisions
- `main` is the owner-designated working branch. This explicit decision overrides the central preference for feature branches for this repository.
- Active implementation is `SmartSorterPro_v4/`.
- The classifier is deterministic heuristic logic, not trained ML/LLM.
- Existing docs and tests remain the sources of truth for product behavior.

## 6. Safety requirements
- Preserve user files, configuration, `sort_log.json`, quarantine, and user settings.
- Never weaken path containment, traversal, symlink/reparse-point, journal-validation, no-overwrite, or recovery guarantees.
- Tests use synthetic data in isolated temporary directories.
- No destructive Git operations or history rewriting without separate explicit approval.
- Do not expose secrets or personal file paths.

## 7. Acceptance criteria
1. AI agents have one clear project entry point and required reading sequence.
2. The pinned central standards revision is explicit and access failures are disclosed.
3. `main` is unambiguously designated as the working branch.
4. Copilot general and path-specific instructions have valid `applyTo` patterns.
5. Instructions scope Python guidance to v4 and tests guidance to v4 tests.
6. Safety invariants listed above are explicit and consistent with existing docs.
7. No product code, tests, runtime dependencies, configuration, installer, or CI files are changed.
8. The resulting documentation is internally consistent and links resolve.
9. A final report identifies commit, changed files, verification, and limitations.

## 8. Risks
- Copilot clients may differ in path-specific instruction support; validate References in the actual client.
- Private central standards may be unavailable to some agents; agents must report this rather than assume access.
- Existing documentation can become stale; relevant sources of truth must be updated when product behavior changes.
