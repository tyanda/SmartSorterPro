# SmartSorterPro 4.2 — Audit Findings and Remediation

Base: `3ed4dbd040bbbc3676278085648a7f4683e9e306` (`main`).
Working branch: `fix/audit-hardening-4-2`.

## Changes in this branch

1. **GUI lifecycle:** sorting, analysis and Undo workers are non-daemon. Worker startup failure releases the operation lock and restores controls.
2. **Classifier:** MP4 uses the ISO-BMFF `ftyp` marker at offset 4; TIFF byte-order headers are alternatives; RIFF subtypes are checked at offset 8 for WEBP, AVI and WAV. User-configured name patterns now match token boundaries.
3. **Monitoring/configuration:** polling computes a metadata-only directory snapshot and skips the full sort callback when no entry metadata changed. Config category keys and folder aliases are validated as safe path components. `.flp` is assigned to `Music_Projects`, not `Audio_Pro`.
4. **Undo recovery:** when the destination is missing but the source path is occupied, the journal entry is retained and reported as ambiguous instead of being silently discarded.
5. **Evidence/tests:** regression tests cover worker-start failure, signature variants, custom pattern boundaries, unsafe config components, unchanged polling snapshots and ambiguous Undo state.

## Remaining limitations

- Windows GUI, Drag & Drop, watchdog integration and installer behavior still require a manual run on a clean Windows 10/11 machine.
- Polling snapshots use metadata and can miss content changes that preserve both file size and modification timestamp.
- `ftyp` identifies the ISO Base Media File Format family, including MP4/MOV-compatible files, not only MP4 brands.
- TOCTOU exposure cannot be eliminated completely by path revalidation alone.
- Existing Undo journals have no file identity/fingerprints. Ambiguous source-present/destination-missing entries are preserved for manual recovery.
- Branch CI has not yet run; the PR Windows workflow is the acceptance gate.

## Verification status

No local Windows runtime or GUI execution is claimed. All added regression tests must pass in PR Windows CI before merge. `main` is not modified.