---
name: bash-set-u-export-same-line
description: "Avoid 'unbound variable' crashes when exporting and immediately using a variable under bash set -u in the same command. Use when a shell script with set -u dies silently on an export line that assigns and reads the same variable, or when a wrapper script hangs waiting for a child that exited with no output."
---

# bash export under set -u: assign then use

Under `set -u` (treat unset variables as errors), bash expands **all** arguments of a command such as `export` or `local` before the command performs any assignment. Writing `export A="${B:-default}" C="$A"` on one line fails: `$A` is expanded before `A` is assigned, and bash aborts with "unbound variable".

## The trap

```bash
#!/usr/bin/env bash
set -euo pipefail
export FOO="${BAR:-hello}" BAZ="$FOO"   # dies: FOO unbound at expansion time
```

The error goes to stderr of the shell, not to the caller's stdout. A wrapper that launches this script and waits for an output file sees the script exit silently and waits until its own timeout.

## Fix

Split into separate commands:

```bash
export FOO="${BAR:-hello}"
export BAZ="$FOO"
```

Each line is a separate command; the first assignment is performed before the next line is expanded.

## Diagnosis

When a script under `set -u` hangs with no output:

1. Read the **called script's** stderr, not the wrapper's. The "unbound variable" message is there.
2. Look for any builtin call that assigns and reads the same variable in one command: `export X=... Y="$X"`, `local x=... y="$x"`, `declare`, `readonly`. A bare assignment list without a command (`VAR=a OTHER="$VAR"`) is processed left to right in bash and does not have this problem.
3. Check that every variable referenced on the right side of an assignment is either already set or uses `${VAR:-default}` syntax — but even `${VAR:-default}` does not help when the same variable is read by another assignment in the same command.
