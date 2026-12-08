---
applyTo: "SmartSorterPro_v4/**/*.py"
---

# Python implementation instructions

- Follow `AGENTS.md`, `docs/AI/PROJECT_CONTEXT.md`, and the pinned TYANDA standards.
- Target Python 3.10+ and preserve compatibility with the Python 3.12 Windows CI environment.
- Keep module responsibilities aligned with `docs/ARCHITECTURE.md`: core, ai, gui, monitoring, and utils.
- Prefer explicit, typed, testable functions and clear error handling. Avoid broad exception swallowing.
- Treat all paths and journal/configuration data as untrusted input.
- Resolve and validate paths against the selected root. Preserve protection against absolute paths, traversal, symlinks, junctions, and reparse points.
- Never overwrite existing destinations. Preserve source files until destination publication succeeds.
- Keep sorting non-recursive unless a separately approved specification changes that contract.
- Preserve cancellation semantics, journal-before-move ordering, recoverability, and quarantine behavior.
- Do not mutate user data in import-time code or tests.
- Avoid new dependencies unless necessary and approved.
- Do not call the heuristic classifier an ML/LLM model.
