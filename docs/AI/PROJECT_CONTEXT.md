# SmartSorterPro — AI Project Context

## Repository identity
- Repository: `tyanda/SmartSorterPro`
- Owner-designated working branch: `main`
- Active product: SmartSorterPro v4
- Active source root: `SmartSorterPro_v4/`
- Target OS: Windows 10/11
- Python support: 3.10+; Windows CI currently uses Python 3.12.

## Standards
Central source: [TYANDA-AI-STANDARDS](https://github.com/tyanda/TYANDA-AI-STANDARDS)
Pinned revision: `d3e41763d18d7d1292a5d6319f5a329133b6a520`

Required central documents:
- `AGENTS.md`
- `SKILL.md`
- `standards/GIT-SAFETY.md`
- `standards/WORKFLOW.md`

The central repository is private. A URL alone does not prove access. AI tools must retrieve the pinned files through an authorized GitHub connection or user-provided copies and disclose any access failure. Do not silently use the latest default branch instead of the pinned revision.

Project adapter and entry point: repository-root `AGENTS.md`.
Copilot global instructions: `.github/copilot-instructions.md`.
Path-specific instructions: `.github/instructions/`.

## Branch policy
The owner explicitly designated `main` as the working branch for SmartSorterPro. This project-level decision overrides the central default preference for feature branches. Do not create/switch branches unless the owner explicitly changes this policy. Verify live branch and HEAD before Git operations.

## Product architecture
The supported application entry point is `SmartSorterPro_v4/main.py`.
- `core/`: sorting, path safety, configuration, hashing, Undo.
- `ai/`: deterministic heuristic classifier (not trained ML/LLM).
- `gui/`: CustomTkinter NEXUS interface. `gui/shell/` owns persistent navigation/header/layout; `gui/views/` contains eight screens; `gui/theme/` owns visual tokens; `gui/components/` contains reusable surfaces; `gui/services/ui_event_dispatcher.py` queues worker results for main-thread dispatch.
- `monitoring/`: Polling and Watchdog monitors with explicit quiescence checks; GUI mode changes are serialized by the Application Shell controller.
- `utils/`: file/dependency utilities.
- `tests/`: v4 regression and safety tests.

Root legacy monolith and v3 are retained historical code, not the active implementation.

## UI architecture

The active v4 GUI uses the NEXUS / Dark Graphite design system and a persistent Application Shell with eight views: Dashboard, Analysis, Sorting, Protection, History, Recovery Journal, Monitoring and Settings. Views render state and forward user actions to `gui/app.py`; core modules remain responsible for file operations.

The core Analysis planner now returns an immutable per-file `SortPlan`; the Analysis view displays its rows in a viewport-rendered table with in-memory search and sorting. The legacy `sort_directory()` tuple API remains backward-compatible. Operation progress and cancellation are exposed in a persistent Application Shell strip, including while another view is active. The History screen is a read-only global append-only archive of operation metadata; the separate Recovery Journal screen shows the selected folder's current `sort_log.json` and remains the only source for Undo. Settings retains the System/Dark/Light appearance selector and provides a guided category/rule editor for extensions, folder aliases, filename patterns and date-sort categories. Built-in classifier category names remain fixed; user-defined categories can be renamed or deleted. Monitoring exposes persisted Polling/Watchdog selection and the states Stopped, Starting, Running, Stopping and Failed. A mode switch waits for the old monitor's observer/callback work to stop before starting the replacement; unavailable Watchdog is reported explicitly and never silently represented as Polling.

## Critical invariants
1. Sorting processes files at the selected folder's top level only; no recursive sorting.
2. Project Protection remains enabled by default and must not be weakened casually.
3. Destination paths must remain inside the selected root; traversal, absolute paths, symlink and Windows reparse-point escapes are blocked.
4. The complete Undo journal is validated before the first restore mutation.
5. Existing destinations are never overwritten.
6. Journal publication precedes file moves; incomplete operations remain recoverable.
7. Duplicate files go to `.SmartSorterPro_Quarantine`; quarantine is not permanent deletion.
8. Preserve `sort_log.json`, configuration, quarantine data, and user settings.
9. User settings in `%APPDATA%\\SmartSorterPro` must survive install/update/uninstall.
10. Tests and smoke tests use isolated temporary directories and synthetic data.

## Verification
Windows CI compiles v4, runs pytest, builds the EXE/installer, executes packaged smoke tests, and checks install/uninstall plus user-settings preservation. CI does not replace manual GUI, Drag & Drop, monitor lifecycle, and clean-machine acceptance on Windows.

## UI/UX design source of truth
- Imported reusable skill: `.agents/skills/ui-ux-design/SKILL.md`.
- SmartSorterPro-specific UI rules: `.agents/skills/ui-ux-design/SMARTSORTERPRO-ADAPTER.md`.
- UI/UX design index and authoritative redesign documents: `docs/design/README.md`.
- The skill's upstream GitHub URL was not provided or verified; provenance is documented in `.agents/skills/ui-ux-design/SOURCE-AND-USAGE.md`.

## Documentation sources of truth
- `README.md`: product overview and setup.
- `docs/ARCHITECTURE.md`: implementation architecture and safety boundaries.
- `docs/DEVELOPMENT.md`: development and test workflow.
- `docs/USER_GUIDE.md`: user-facing behavior and safe operation.
- `docs/BUILD_RELEASE.md`: packaging and release verification.
- `docs/ROADMAP.md`: current status and remaining work.

Do not duplicate these documents unnecessarily. Update the relevant source of truth when implementation changes.
