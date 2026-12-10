# SmartSorterPro Monitoring Mode and Lifecycle — Implementation Notes

**Date:** 2026-12-10  
**Scope:** Task 5 of the approved UI/UX expansion plan  
**Implementation commit:** \`48d20c7e8f024257189471c5c71e04e5c6e8dc86\`  
**Lifecycle-test follow-up:** \`afc09f64a73c815354f5af54a0d6937c2bb7cc8b\`  
**Windows CI:** [Run 48477707045](https://github.com/tyanda/SmartSorterPro/actions/runs/48477707045), terminal success

## User-facing behavior

- Monitoring view provides a persisted Polling/Watchdog selector.
- Lifecycle state is explicit: \`Stopped\`, \`Starting\`, \`Running\`, \`Stopping\`, \`Failed\`.
- Requested mode and actually active mode are tracked separately.
- Watchdog dependency unavailability is shown as an error. The application does not silently start Polling while presenting Watchdog as active.
- Changing modes while monitoring is active first stops the current monitor, verifies its observer/callback work has drained, then starts the requested mode.
- Repeated start/stop actions during a transition are ignored.
- The selected working folder cannot be changed while monitoring is active or transitioning.
- Window close waits for a monitor transition worker and in-flight callbacks to finish.

## Lifecycle safety contracts

### Polling

- Polling's Tk \`after()\` scheduler is stopped on the Tk thread.
- The worker transition waits for the Polling callback lock to become available.
- The next mode is not started while a Polling callback is still executing.
- Startup scheduling failures are surfaced as Failed rather than reported as Running.

### Watchdog

- The event handler is stopped and pending debounce timers are cancelled.
- The observer thread is joined and retained if it has not exited.
- A replacement monitor cannot start while the previous observer remains alive.
- The callback lock is drained before the controller marks the old monitor quiescent.
- A failed observer shutdown remains visible and blocks a replacement mode.

### Controller

- Stop/start transitions are serialized.
- Background shutdown work publishes a UI event; all view updates and replacement starts occur on the Tk thread.
- A failed stop never starts the requested replacement.
- Close waits for the transition worker and monitor quiescence rather than abandoning a background callback.

## Regression tests

\`tests/test_monitoring_lifecycle.py\` covers:
- quiescence wait and timeout behavior;
- Polling stop with an in-flight callback and no callback after stop;
- Watchdog observer retention until the observer thread exits;
- cancellation of pending Watchdog debounce timers;
- mode switching only after the previous callback lock is released;
- failed stop preventing a replacement monitor from starting;
- Watchdog unavailable without silent Polling fallback;
- Polling startup failure without starting Watchdog as a fallback;
- repeated toggle during a transition;
- selected-folder changes blocked while monitoring is active;
- window close waiting for the transition worker.

## Windows CI result

Run 48477707045 completed successfully:
- \`python -m pytest -q tests\`: **281 passed in 4.32s**.
- Python module compilation passed.
- Analysis synthetic model benchmark passed:
  - 1K rows: filter 1.38 ms, sort 0.22 ms, viewport 1K 1.32 ms.
  - 5K rows: filter 6.12 ms, sort 1.04 ms, viewport 1K 1.29 ms.
  - 20K rows: filter 23.45 ms, sort 4.04 ms, viewport 1K 1.30 ms.
  - Viewport pool remained 21 rows / 126 row widgets.
- v4 EXE and installer build passed; release artifacts verified.
- Packaged EXE smoke test passed.
- Install, installed EXE smoke test, uninstall and user-data preservation passed.

The Analysis benchmark measures the synthetic in-memory model and viewport pool, not Tk rendering or filesystem scanning.

## Remaining acceptance

Windows CI does not replace manual review of the Monitoring screen, keyboard/focus behavior, DPI scaling, live Polling/Watchdog switching on a real folder, and close behavior during a real long-running monitor sort. These remain part of the final Windows acceptance task.
