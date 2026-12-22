---
name: long-test-orchestration-waiting
description: "Wait productively for long-running test infrastructure such as a cold Android emulator boot. Use when a run is silent and you must decide whether it is still working or hung: monitor the log modification time, set a deadline for each phase, stop only your own stalled process, and prepare independent parts of the report meanwhile."
---

# Productive waiting during long test infrastructure setup

A cold AVD boot on a slow or shared host can take many minutes before the emulator is ready for test execution. Silence in the log does not mean the run is hung; it may mean the emulator is still booting. Distinguish productive waiting from stalled execution.

## Prepare report skeletons while waiting

While the emulator boots or a long test suite runs, prepare sections of the final report that do not depend on test results: acceptance matrix headers, verdict placeholders, environment descriptions. This work is independent of the test outcome and can be completed during the wait. When the test finishes, only the result-dependent sections remain.

## Monitor progress by log mtime, not by silence

A log that has not been written to for several minutes is not necessarily stalled. Check the modification time of the log file and compare it with the current time. For emulator boots, a cold start on a loaded host can legitimately be silent for several minutes, so measure the normal boot time on your host once and use it as the reference.

```bash
stat -c '%Y %n' /path/to/test.log
# Compare with: date +%s
```

If the mtime is recent (within the last 2-3 minutes), work is in progress. If the mtime is older than the usual silence of this phase (the measured boot time, or the test timeout for a running test), investigate further.

## Set a deadline and act on it

Before starting a long run, decide on a maximum acceptable duration. For a cold emulator boot, take about twice the measured normal time; for a test suite, use the configured timeout. If the deadline passes with no progress:

1. Check for the process: `pgrep -af <pattern>` or `adb devices` for emulators.
2. If the process is alive but stalled, consult diagnosis skills (e.g., `android-emulator-mid-run-death-diagnosis`, `maestro-failed-step-diagnosis`).
3. Stop the stalled process, but only the one you started. Its kernel locks disappear with it; do not delete lock files to get past them.
4. Restart the run, possibly with a different configuration or after clearing stale state.

Do not wait indefinitely for a stalled run to "finish on its own." A deadline without action is not a deadline.

## Distinguish boot time from hang time

A slow boot is not a hang. An emulator that has reported `sys.boot_completed=1` and then writes nothing for minutes while tests should be running probably is. The transition from "booting" to "running tests" is visible in the log: look for the test runner starting, the first test case, or the accessibility service connecting. Before that transition, long silence is expected.

## Use the wait for independent verification

While waiting for a long run, verify independent aspects: check that the report structure matches the acceptance criteria, confirm that snapshot directories exist and are writable, review the test plan for gaps. Do not use the wait to edit code or change test parameters; that work belongs to a separate step after the run completes.
