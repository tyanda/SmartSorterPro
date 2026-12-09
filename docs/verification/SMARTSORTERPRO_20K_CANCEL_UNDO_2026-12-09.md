# SmartSorterPro 4.2.0 — 20K Cancel → Undo Windows Acceptance

**Date:** 2026-12-09  
**Repository:** `tyanda/SmartSorterPro`  
**Tested source commit:** `61536acb97604a6d1438337a490c4d50b9cc6eb2`  
**Application version:** `4.2.0`  
**Scope:** Windows GUI responsiveness during mid-move cancellation and recovery of the completed moves through Undo.

> This report records one focused stress-acceptance scenario. It does not mark the complete Windows manual-acceptance checklist or public release as complete.

## Build

The local Windows build was run from the clean verification clone after it was fast-forwarded to the source commit above.

- Command: `.\build.ps1`
- PyInstaller EXE build: completed.
- Inno Setup compile: completed successfully.
- Installer: `Output\SmartSorterPro_Setup_v4.2.0.exe`
- Reported installer size: **25.24 MB**.
- Build script reported: `Build completed successfully.`

The installer script packages `dist\SmartSorterPro.exe` and `icon.ico`. The package was built successfully; a separate manual install/update/uninstall cycle on this workstation is still pending.

## Synthetic fixture and cancellation

The disposable fixture contained **20,000 synthetic TXT files**. The operation journal also included one planned JSON backup-file move, resulting in **20,001 planned move entries**.

Observed application behavior during sorting:

- The GUI remained responsive when cancellation was requested during the move phase.
- The application displayed its cancellation result rather than entering the previously observed unresponsive state.
- The UI showed 594 moved files and 0 sorting errors at cancellation.
- The application screenshot showed a reported processing rate of 662.1 files/second; this is an application-reported value, not an independently benchmarked throughput measurement.

## Journal and filesystem reconciliation after cancellation

The active journal was readable and reported:

| Field | Result |
|---|---:|
| Journal version | 4.1 |
| Planned `moves` entries | 20,001 |
| `failed` entries | 0 |
| Source missing / destination present | 594 |
| Source present / destination absent | 19,407 |
| Both source and destination present | 0 |
| Neither source nor destination present | 0 |
| Invalid or unsafe entries in the read-only reconciliation | 0 |

The 19,407 not-moved entries consisted of 19,406 TXT files and one backup JSON file. The backup JSON remained in the fixture root. The active `sort_log.json` was retained for recovery at this stage.

## Undo and final-state verification

After Undo, the following filesystem checks were recorded:

| Check | Result |
|---|---:|
| Expected TXT filenames | 20,000 |
| TXT files found in the root | 20,000 |
| Missing expected filenames | 0 |
| Empty TXT files | 0 |
| TXT files remaining under `Docs` | 0 |
| Backup journal preserved | Yes |
| Active `sort_log.json` remaining after completed Undo | No |

The post-Undo name/count checks passed. **A per-file SHA-256 comparison against the fixture generator's original expected contents was not repeated in this specific 2026-12-09 rerun**, so this report does not claim a fresh byte-for-byte content verification for all 20,000 files.

## Result

**PASS — focused 20K mid-move cancellation and Undo state-recovery scenario.**

The test supports the following conclusions:

1. The updated GUI handled mid-move cancellation without the previously observed UI freeze.
2. The journal represented the full operation plan and could be reconciled against the actual filesystem state.
3. After Undo, all 20,000 expected TXT filenames were present in the root, none were missing or empty, no TXT files remained under `Docs`, the backup journal remained, and the active journal was cleared.

## Installer checksum, installation, and settings preservation

The generated installer was measured on the Windows workstation:

- File: `Output\\SmartSorterPro_Setup_v4.2.0.exe`
- Size: **26,463,669 bytes** (PowerShell reported 25.24 MB).
- SHA-256: `A139E18DF46663E391871A2688E56758A6C39A035B9BA8A9A3ED6DBA0D2771FB`.

The installer was launched with elevation. The first registry query looked for an exact `DisplayName = SmartSorterPro` and returned no match. A broader query then found the localized Inno Setup uninstall entry:

- Display name: `SmartSorterPro, версия 4.2.0`.
- Display version: **4.2.0**.
- Install location: `C:\\Program Files (x86)\\SmartSorterPro\\`.
- Uninstall command: `C:\\Program Files (x86)\\SmartSorterPro\\unins000.exe`.
- Installed executable: `C:\\Program Files (x86)\\SmartSorterPro\\SmartSorterPro.exe` — present.

The initial exact-name query's `NOT FOUND` was a query mismatch caused by the localized display name, not evidence of a failed installation.

The existing `%APPDATA%\\SmartSorterPro\\user_settings.json` was present before launching the installer. Its SHA-256 before and after the installation check was identical:

- Before: `119CECA080E08956BC25831029048F32D40C4E52E480830299D6C083A43D7B32`.
- After:  `119CECA080E08956BC25831029048F32D40C4E52E480830299D6C083A43D7B32`.
- Result: **PASS — settings file content unchanged**.

The installed binary was also compared to the freshly built executable using SHA-256:

- Build EXE: `B051754D9A10F0D8C5335BEF122CA0710867A5D1640E6C1939AAF4DB77A11E57`.
- Installed EXE: `B051754D9A10F0D8C5335BEF122CA0710867A5D1640E6C1939AAF4DB77A11E57`.
- Result: **PASS — installed executable is byte-identical to the build output**.

The registry entry, version, install location, and installed executable existence are confirmed. Launching the installed executable and verifying its visible GUI version, as well as uninstall behavior, remain separate checks.

## Remaining release checks

This focused stress test does **not** replace the remaining checks in `SMARTSORTERPRO_WINDOWS_MANUAL_ACCEPTANCE_4_2.md`. Still required before declaring the full release accepted:

- Install the generated installer on the target Windows machine and verify first launch.
- Verify installation over a previous test installation and preservation of `%APPDATA%\SmartSorterPro\user_settings.json`.
- Verify uninstall leaves user settings and user-selected files untouched.
- Complete the other applicable manual GUI, sorting, quarantine, conflict, monitoring, and clean-machine checks.
- Record the installer SHA-256 and exact Windows build in the release record.
- Resolve the repository's currently unset license before public distribution.
