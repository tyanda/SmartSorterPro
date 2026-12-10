# SmartSorterPro UI/UX — Operation Guard Follow-up

**Date:** 2026-12-10  
**Baseline:** `main` at `0714cbdef35813f03ad541da7da293edaca1b956`  
**Scope:** manual-sort confirmation, recovery-journal guard and analysis-result scoping.

## Implemented

- Manual sorting now requires an explicit confirmation before acquiring the operation lock or starting a worker.
- The confirmation identifies the selected folder and states that only ordinary top-level files are processed.
- When a successful, error-free dry-run exists for the same selected folder, the confirmation includes its real counters: planned moves, duplicates, skipped files and errors. It warns that the counts can change if the folder contents change.
- When no matching successful analysis exists, the confirmation recommends running analysis first. The user can still explicitly proceed.
- A pre-existing `sort_log.json` blocks a new manual sort with an explanation. The journal is not deleted or overwritten; the user is directed to inspect and complete recovery first. The core's no-overwrite publication remains the final safety boundary for races.
- The last successful dry-run is associated with its source folder. The Analysis view no longer presents counters from a different selected folder.
- The idle header status now uses the existing semantic success token rather than muted secondary text.

## Preserved boundaries

- No changes to sorting, classification, quarantine, Undo journal schema, path safety, Project Protection or monitor lifecycle algorithms.
- No new runtime dependencies.
- No fabricated per-file preview rows or remaining-file estimates.
- The single folder-local recovery journal remains the current History scope.
- Configuration remains read-only in Settings. Malformed configuration already falls back safely in the loader; a richer user-facing diagnostic is a separate task.

## Verification

Automated tests were added for confirmation copy, same-folder analysis scoping, cancellation of the confirmation flow, refusal to start when a recovery journal already exists and successful-dry-run association.

The Windows Actions workflow is the required runtime verification for this commit. Its result must be recorded after the run completes. Interactive keyboard/focus, Drag & Drop, DPI and visual acceptance still require a Windows desktop and are not claimed as completed here.
