---
applyTo: "SmartSorterPro_v4/tests/**/*.py"
---

# Test instructions

- Tests must be deterministic, isolated, and safe to run repeatedly on Windows.
- Use temporary directories and synthetic files only; never use personal folders or real user data.
- Assert both the expected result and preservation of original files/state on failure.
- For sorting and cancellation, cover journal publication order, partial execution, rollback/recovery, and no data loss.
- For Undo, cover full-journal validation before mutation, malformed/tampered entries, conflicts, stale planned moves, and preservation of incomplete journals.
- For path safety, cover absolute paths, traversal, ADS/reserved Windows names, symlink/junction/reparse-point escapes, and root containment.
- For Project Protection, test positive markers and false positives/negatives without weakening established protections.
- For configuration, test malformed nested types, default sanitization, forward-compatible unknown keys, and persistence.
- For monitoring/GUI lifecycle, test stop/close/cancel behavior and ensure no callback starts work after shutdown.
- For release smoke tests, isolate all file operations and verify user settings are preserved.
- Never weaken assertions merely to make a test pass. Add regression coverage for every confirmed bug.
