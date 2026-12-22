---
name: adb-timeout-retry
description: "Wrap adb calls in a timeout-and-retry layer so a single hung adb invocation does not crash the whole test scenario, and turn a second hang into a distinct, diagnosable failure. Use when writing Python-based adb test drivers, uiautomator dump wrappers, shell scenario runners, or any adb automation where a stalled subprocess must not abort the run and where a hang must be told apart from an application failure."
---

# ADB timeout retry

A single hung `adb` call must not crash the whole test scenario. Wrap every adb invocation in a timeout-and-retry layer, validate output before acting on it, and test the wrapper locally without a device.

## The wrapper pattern

```python
import subprocess

def adb(*args, timeout=30):
    """Run an adb command with timeout. Retry once on TimeoutExpired.
    Return empty string on second timeout so pollers keep polling
    instead of crashing."""
    for attempt in range(2):
        try:
            return subprocess.run(
                ["adb", *args],
                capture_output=True, text=True,
                timeout=timeout,
            ).stdout.strip()
        except subprocess.TimeoutExpired:
            if attempt == 1:
                return ""
```

Key rules:
- **Exactly one retry.** Two total attempts (original + one retry). More retries mask a broken device; zero retries waste a transient hang.
- **Return empty string on second timeout.** Polling loops (waiting for a screen, waiting for boot) continue polling instead of crashing. The caller decides whether empty means "not yet" or "give up."
- **Intentionally fatal edge cases.** Some calls must NOT silently return empty — for example, reading the SDK version at scenario start. If a continuation with an empty value is more dangerous than a crash, let it raise. Document which calls are fatal vs. retriable.

## uiautomator dump: check output before reading the file

After `uiautomator dump`, **only** read the XML file if the command output contains `dumped to` (or the expected success marker). Otherwise you risk reading a stale XML left over from a previous attempt and asserting against an old screen.

```python
def dump_ui(timeout=15):
    out = adb("shell", "uiautomator", "dump", timeout=timeout)
    if "dumped to" not in out:
        return None  # dump failed; do NOT read the file
    return adb("shell", "cat", "/sdcard/window_dump.xml", timeout=10)
```

The trap: a timed-out dump may still leave a previous XML on disk. Reading it blindly gives a false pass — the assertion succeeds against the old screen while the current screen is unknown.

## Local testing without a device

Test the retry logic locally by mocking `subprocess.run`:

1. Import the runner module via `importlib` (with the main block under `if __name__ == "__main__"` guarded).
2. Substitute `subprocess.run` with a function that raises `TimeoutExpired` on a schedule and records all calls.
3. Assert:
   - The wrapper retried exactly once (two total calls).
   - `cat` was NOT called after a failed dump.
   - The return value is empty string after two timeouts.

```python
import importlib, subprocess, unittest.mock

calls = []
def fake_run(cmd, **kw):
    calls.append(cmd)
    if len(calls) <= 1:
        raise subprocess.TimeoutExpired(cmd, kw.get("timeout", 30))
    result = unittest.mock.MagicMock()
    result.stdout = "dumped to /sdcard/window_dump.xml"
    return result

with unittest.mock.patch("subprocess.run", side_effect=fake_run):
    mod = importlib.import_module("runner")
    assert mod.dump_ui() is not None
    assert any("cat" in str(c) for c in calls)  # cat called only after success
```

This catches regressions in retry count and stale-file reads without needing an emulator.

## The second timeout: mark it and keep the state

The empty string keeps a poller alive; it does not tell anyone that the device stopped answering. A hang that
survives the whole run must leave a trace, and it must be distinguishable from the ordinary failure of the
scenario it was running.

- **Wrap the call in a shell timeout with a kill-after.** `timeout -k 5 60 adb ...` sends TERM at the deadline and
  KILL a few seconds later. Without the kill-after, the adb child survives the timeout, keeps the device busy and
  outlives the script that started it.
- **Retry only on the timeout codes.** `timeout` exits with 124 when TERM was enough and with 137 when `-k` had to
  send KILL. Retry exactly once and only for these two - any other exit code is the real answer of adb and must not be
  retried. 137 can also mean that something else killed adb, so write the code into the log.
- **Write a marker on the second timeout.** Put a dedicated line into the run's output log (for example
  `adb hung`) and, better, a marker file next to it. The empty result may still be returned to the caller so the
  poller keeps going, but the marker is what the outer layer reads.
- **Let the orchestrator translate the marker into its own code.** A runner that only knows "the scenario failed"
  will retry the scenario as if the application had broken. Give the hang a separate exit code (a code of its own,
  for example 125, distinct from the ordinary failure code), so the automation can react differently.
- **Capture the state before anything is cleaned up.** When the hang is detected, and before processes are killed and
  the run directory is wiped, save the process list (`ps`), the process tree (`pstree`), the device-side journal and
  the `adb logcat` into the run's artifact directory. After cleanup this evidence is gone.

How to recognise the pattern afterwards: the run directory holds the marker file with the "adb hung" line, the
recorded exit code is the special one (not the ordinary failure code), and the artifact directory holds the process
list, the process tree and the logcat capture.

## Common mistakes

- **Retrying more than twice.** Masks a broken device and delays failure discovery.
- **Reading the dump file unconditionally.** Leads to false passes from stale XML.
- **Returning empty for fatal calls.** An empty SDK version silently continues with wrong branching — worse than a crash.
- **Testing only on a live device.** Timeout logic is hard to trigger manually; mock it.
- **A hang that leaves only an empty result.** The run ends with a failure nobody can classify, and the state that
  would explain it is collected too late or not at all.
- **Cleaning up before capturing.** Processes killed and directories wiped first mean there is nothing left to look
  at when the question "what was the device doing?" is asked.
