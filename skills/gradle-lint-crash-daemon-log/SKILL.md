---
name: gradle-lint-crash-daemon-log
description: "A Gradle lint task failing with 'Unexpected failure during lint analysis' and truncated console output: the full message and stack survive in the Gradle daemon log on the build host. Use when lintAnalyze*/lintDebug* crashes, when the visible log was cut by tail, when a lint crash needs its root cause without another full run, or when the stack must be attributed to compiler infrastructure rather than to a project detector."
---

# Lint crash: the root cause is in the Gradle daemon log

## What happens

A Gradle lint task fails with `Unexpected failure during lint analysis`. The console output was trimmed
(`tail -N` on a long build log), so the exception message and stack look lost, and the failure is about to be
rerun blindly. A blind rerun wastes a run, is a flaky-test retry rather than a diagnosis, and risks losing the
only copy of the evidence.

## What works

The full failure - the complete message and the compressed stack (root exception, file, call chain) - is
written to the Gradle daemon log on the build host:

`~/.gradle/daemon/<gradle-version>/daemon-<pid>.out.log`

1. Pick the daemon log by the time of the failing run; several daemons may exist and logs rotate.
2. Find the failure: `grep -n 'Unexpected failure during lint analysis'`, then read a window around the hit
   (`sed -n 'N-15,N+25p'`) for the message and the stack.
3. Copy the excerpt into the task notes or the report immediately - daemon logs rotate, and the next build can overwrite
   the only copy of the root cause.

This recovers the cause without a rerun.

## How to recognise

- The failing task is `lintAnalyze*` or `lintDebug*`, and the visible output ends abruptly or was cut by
  `tail`.
- The stack contains `LintDriver.handleDetectorError`.
- Frames such as `UElementVisitor.getRelevantDetectors` or `InheritanceUtil.getSuperClasses` mean the crash is
  in the compiler's UAST/FIR resolution infrastructure before any project detector ran: it is not a defect of
  the project's own lint detector. Such a crash is usually flaky infrastructure - locate and record it, but do
  not "fix" it by rerunning until green: after two identical failures, stop and diagnose.
