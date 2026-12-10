# SmartSorterPro Settings Category Editor — Implementation Notes

**Date:** 2026-12-10  
**Scope:** Task 4 of the approved UI/UX expansion plan  
**Active source:** \`SmartSorterPro_v4/\`

## Verified classifier behavior

The active classification pipeline was inspected in \`ai/classifier.py\` and \`core/sort_plan.py\`.

1. Built-in semantic filename patterns run first.
2. Filename-date heuristics run next.
3. Content signatures run next.
4. Configured \`name_patterns\` run after built-in classification.
5. If no category has been selected, the planner checks configured filename patterns and then \`extensions\`.

The extension fallback iterates \`extensions.items()\` in mapping insertion order and stops at the first matching category. Thus duplicate extension ownership is order-dependent. The current \`SmartSorterPro_v4/config.json\` contains no duplicate extension ownership.

The editor therefore rejects cross-category duplicate extensions and exact duplicate filename patterns. It does not silently change the current classifier's first-match behavior or reorder the user's existing maps.

## Built-in versus user-defined categories

Built-in classifier results use stable category identifiers such as \`Docs\`, \`Images_Web\`, and \`Audio_Pro\`. In addition, \`config_loader._deep_merge()\` restores omitted default category keys when loading a partial configuration.

For these reasons:
- Built-in category rules remain editable.
- Built-in category names cannot be renamed or deleted by this editor.
- User-defined categories can be created, renamed and deleted.
- Rename/delete operations update \`extensions\`, \`folder_aliases\`, \`name_patterns\` and \`date_sort_categories\` as one detached in-memory transaction.
- Unknown forward-compatible configuration keys are preserved.

This is an intentional safety boundary. Allowing built-in category rename/delete without changing the classifier and configuration merge contracts would create UI actions that do not persist or would silently change classification results.

## Validation and persistence

- Category and folder names are validated as safe single path components.
- Extensions must use the single-suffix format supported by the current \`os.path.splitext\` lookup.
- Empty/invalid values and duplicate values are rejected.
- Date-sort references must match an existing category exactly.
- Pure helpers return detached copies and do not write files.
- The Settings view uses the existing atomic \`config_loader.save_config()\` and reloads the configuration only after a successful save.
- No parallel config writer, new config file format, runtime dependency, or \`config_loader.py\` behavior change was introduced.

## Test coverage added

- Classifier characterization: first configured category wins when duplicate extensions exist.
- Current default configuration has no duplicate extension owners.
- Create/rename/delete/update operations preserve cross-map references and unknown keys.
- Built-in category rename/delete is rejected; built-in rule edits remain allowed.
- Unsafe names, invalid extensions, duplicate extensions/patterns, empty values, missing date-sort references and malformed maps are rejected.
- Settings comma-separated field parsing/formatting is covered.

## Verification result

Windows Actions run 48475622573 completed successfully:

- `python -m pytest -q tests`: **268 passed in 3.60s**.
- Python module compilation passed.
- Analysis model benchmark passed: 1K rows filter/sort 1.12/0.15 ms; 5K 4.92/0.73 ms; 20K 19.33/2.90 ms. Viewport pool remained 21 rows / 126 row widgets. These are model timings, not Tk rendering timings.
- v4 EXE and installer build passed; release artifacts verified.
- Packaged EXE smoke test passed.
- Install, installed EXE smoke test, uninstall and user-data preservation passed.

## Acceptance boundary

Automated tests and Windows CI verify code paths and packaging. They do not prove the visual layout, focus order, or manual usability of the Settings screen at different Windows DPI scales. Those checks remain in the final Windows acceptance task.
