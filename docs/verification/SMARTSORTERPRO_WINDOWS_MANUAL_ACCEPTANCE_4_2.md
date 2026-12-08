# SmartSorterPro 4.2.0 — Windows Manual Acceptance

**Purpose:** complete the checks that GitHub Actions cannot perform on a real desktop. Run only against disposable test data. Never point this runbook at a production folder or the only copy of personal files.

## 1. Environment and build

- [ ] Windows 10/11, record edition/build.
- [ ] Install the candidate dist/SmartSorterPro.exe or Output/SmartSorterPro_Setup_v4.2.0.exe.
- [ ] Confirm the window title and header show version 4.2.0.
- [ ] Confirm the application starts without Python installed (installed package test).
- [ ] Confirm the GUI log displays INFO entries, including startup and selected folder.

## 2. Disposable fixture

Create a temporary folder, for example %TEMP%\SmartSorterPro-Acceptance, containing:
- plain.txt with unique text;
- 2026-12-08_report.pdf with a small PDF header or a real disposable PDF;
- 2026-12-08_audio.wav with a WAV header;
- Docs\duplicate.txt with content "same duplicate payload";
- duplicate.txt in the selected root with exactly the same content;
- a child folder containing package.json and a sentinel file;
- an external sentinel file and, if Windows permits symlink creation, a file symlink in the selected folder pointing to that external sentinel.

Do not place a .flp project file in this fixture: Project Protection intentionally treats it as a project marker. Test category routing for mix.flp and session.sesx in a separate disposable folder with protect_projects disabled. Record that configuration change and restore it after the test.

Do not create a symlink if policy or permissions prohibit it. Record the skip.

## 3. Analysis and sorting

- [ ] Select the fixture and run Analysis. Confirm no source file or folder is moved or modified.
- [ ] Confirm the dated PDF is not classified as a photo and the dated WAV is classified as audio, not a photo/document.
- [ ] In the separate category fixture, confirm .flp routes to Music_Projects and .sesx routes to Adobe_Projects.
- [ ] Run sorting. Confirm normal files are moved once, duplicate content goes to .SmartSorterPro_Quarantine, and the duplicate counter only increments after the move succeeds.
- [ ] Confirm the protected child project remains byte-for-byte unchanged.
- [ ] Confirm the external sentinel is unchanged and the source symlink is not moved or dereferenced.
- [ ] Create a conflicting file at an original path and run Undo. Confirm the conflicting file is not overwritten and the journal remains for recovery.
- [ ] Remove the conflict, rerun Undo, and confirm all successfully moved files return to their original paths.

## 4. Cancellation and concurrency

- [ ] Start sorting a fixture with many disposable files and cancel during the move phase.
- [ ] Confirm the journal remains and Undo restores completed moves while leaving never-moved sources intact.
- [ ] Enable Polling, add a new file, and confirm it is processed after the next interval.
- [ ] Leave the folder unchanged and confirm repeated full passes are not launched on every interval.
- [ ] While a monitored sort is active, stop monitoring and request Undo. Confirm Undo waits for the current sort operation and does not race the journal.
- [ ] Repeat with Watchdog if enabled.
- [ ] Close the window during an active sort/Undo/monitor callback. Confirm it waits for the worker and exits without a Tcl/Tk traceback or orphaned worker.

## 5. Installer lifecycle

- [ ] Install over a prior test installation.
- [ ] Confirm %APPDATA%\SmartSorterPro\user_settings.json survives update.
- [ ] Uninstall and confirm user settings remain.
- [ ] Confirm no user-selected files outside the installation directory are deleted.

## 6. Record the result

Record Windows build, installer SHA-256, test date, each checkbox result, and relevant log excerpts. Mark the release accepted only when every applicable check passes. Any skipped symlink check must be explicitly recorded and should be repeated on a Windows system where creating a test symlink is permitted.
