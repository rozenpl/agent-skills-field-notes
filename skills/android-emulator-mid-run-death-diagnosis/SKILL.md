---
name: android-emulator-mid-run-death-diagnosis
description: "Diagnose why a QEMU Android emulator died in the middle of a run: tell a crash from an orderly external kill, find the killer among host locks and reapers, and prevent duplicate-launch kills caused by an empty AVD-name probe under load. Use when an emulator disappears mid-run on a shared test host with per-emulator locks and parallel runs."
---

# Emulator died mid-run: crash or kill, and who did it

On a shared test host with several emulators, a QEMU process can vanish mid-run either from an internal GL crash or because something killed it. The log lines look similar; the diagnosis below separates them.

## 1. Read the emulator log whole (it is small, ~10 KB)

Look for:

- `context was preempted`, `Failed to restore previous context: <code>` (12297 = EGL_BAD_MATCH) — GL crash signatures.
- `Wait for emulator (pid N) 20 seconds to shutdown gracefully before kill` — **this alone is NOT a crash sign**. It comes from the emulator support library and accompanies any graceful shutdown, including a routine `adb emu kill` issued by a neighbouring run switching AVDs.

Crash = a series of GL errors (preempted/EGL) *before* that line, with no external killer. Anything else = someone shut it down.

## 2. Find the killer

Compare the death timestamp with:

- the holders of the host's per-emulator (AVD) lock files,
- the host reaper/watchdog log,
- the previous scenario's teardown: if the emulator dies right after a scenario passed and the following
  scenarios report the device bridge offline, suspect that scenario's cleanup. A scenario's own cleanup may stop only
  what the scenario itself started; the emulator and the device bridge belong to the whole run and are stopped only by
  the runner's final teardown.

If every lock at the moment of death was held by the victim run itself, there was no external killer — the death is internal.

## 3. Confirm who printed a suspicious line

Log lines do not say which binary printed them. Search the binaries:

```bash
strings -n 8 <binary> | grep "<line fragment>"
```

This distinguishes qemu itself, the `emulator` wrapper, and the shared support library.

## 4. Hidden cause: duplicate launch of the same AVD

Checking "is this AVD already running" with a single `adb emu avd name` under load can return **empty while the emulator is alive**. A naive runner then starts the same AVD again, and the new instance kills the live holder after the emulator wait-before-kill grace period (~20 s). Protection:

- retry the name probe up to 4 times with 5 s pauses, plus `adb get-state`;
- if the device answers but the AVD name stays empty — **refuse the run**, do not launch a duplicate.

## 5. If the emulator dies only under parallel neighbours

Do not chase qemu tuning parameters. Serialize instead: for the whole run, take the locks of the other emulators as well (extra fds, one per lock); other runs then wait in the lock queue instead of colliding with yours.
