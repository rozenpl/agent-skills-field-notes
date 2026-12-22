---
name: gradle-eagain-jvm-tool-options
description: "A Gradle/JVM build in a container with a pids/memory limit fails with EAGAIN or \"unable to create native thread\", or \"Gradle build daemon disappeared unexpectedly\". Use on a JVM/Gradle build failure in a limited container: first measure the limits and attribute the processes, do not rewrite the build."
---

# Gradle/JVM in a limited container: EAGAIN and "daemon disappeared"

## The answer

`EAGAIN` / "unable to create native thread" in a container with a `pids.max` limit is usually an exhausted process budget, not a config bug. Measure the limits and attribute the processes first; do not kill other people's processes without their owner's permission.

## Steps

1. **Match the limits against current use.** `cat /sys/fs/cgroup/pids.current`, `cat /sys/fs/cgroup/pids.max`, `cat /sys/fs/cgroup/memory.current`, `cat /sys/fs/cgroup/memory.max`. Criterion: you can see how much budget is used and how close to the ceiling.

2. **Attribute the processes.** `ps -eo user,pid,ppid,stat,etime,cmd` filtered to gradle/kotlin. Distinguish the current command's processes from other runs; zombies (`STAT=Z`) are already finished and are not removed by a signal - their parent (PPID) or a container restart reaps them. Kill other live processes only with their owner's permission.

3. **Soften the budget for your own run.** `JAVA_TOOL_OPTIONS="-XX:+UseSerialGC -XX:TieredStopAtLevel=1 -XX:CICompilerCount=1"` plus `gradle --no-daemon --max-workers=1` - fewer threads per JVM. Criterion: the build passes.

4. **Do not assign a cause to "daemon disappeared" by default.** It can be memory (OOM), but do not assert without evidence: check `memory.events` (`oom_kill`) or `dmesg`. Without evidence, write "cause not established" and name what was checked and what to look at next (the OOM log, a container restart as a last resort).

## Completion

- limits measured, processes attributed;
- your own parameters softened, other processes not touched without permission;
- the build passed, or an unestablished cause and the next step are named.
