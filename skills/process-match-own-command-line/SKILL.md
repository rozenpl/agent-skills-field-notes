---
name: process-match-own-command-line
description: Process searches that match the command line of the search itself - pgrep -f, pkill -f, ps | grep and "is it busy" checks over ps args - especially when run through ssh or bash -c. Use when ssh host 'pkill -f ...' exits with 255 and nothing else happens, when a remote command dies with "Connection closed" right after a pkill, when a wait loop "until the process is gone" never ends although the process finished, when a busy or already-running check always says busy, or when writing any watchdog, lock or kill step that finds processes by a pattern. Covers why pgrep excludes itself but not its parent shell, the bracket trick, matching by pid or exact name, and the same trap in self-written busy checks.
---

# Process searches that find themselves

## The mechanism

`pgrep -f PATTERN` and `pkill -f PATTERN` match PATTERN against the **full command line** of every process. They exclude their own process. They do not exclude their parent.

When the command runs through a shell that received the whole command as an argument, the parent's command line contains the pattern:

```bash
ssh host 'pkill -f my-worker.py; echo done'
```

On the remote side sshd starts `bash -c 'pkill -f my-worker.py; echo done'`. That bash process's command line contains `my-worker.py`. `pkill` skips itself, matches the bash, and kills it. The ssh session ends with exit code **255**, `done` is never printed, and anything after the `pkill` in the same command never runs. Whether the real worker was killed first depends on ordering and is not something to rely on.

Why it looks intermittent: when the remote command is a single simple command (`ssh host 'pkill -f my-worker.py'`), bash usually replaces itself with that command instead of forking, so no shell with the pattern remains and the kill works. Add `; echo done`, a pipe, an `&&` or a loop, and the shell stays as the parent and gets killed. The same habit works on Monday and kills the session on Tuesday.

The same happens with `bash -c` in cron lines, `sh -c` from Python's `subprocess(..., shell=True)`, `sudo sh -c`, `docker exec ... sh -c`, `systemd-run` wrappers - any layer that keeps the pattern in its argv.

`pgrep -f` fails the other way, quietly: it reports the parent shell as a match, so a loop like

```bash
ssh host 'while pgrep -f nightly-export >/dev/null; do sleep 10; done; echo finished'
```

waits forever. The export finished long ago; the loop is waiting for itself.

## Fixes, in order of preference

**Use the pid.** If you started the process, keep its pid (`$!`, a pid file, the service manager's `MainPID`) and act on that. `kill "$(cat /run/worker.pid)"`, `systemctl kill worker.service`. Nothing pattern-based can match the wrong thing. A pid file can be stale and the pid reused: compare the start time and command line (`ps -o lstart=,args= -p "$pid"`) before you signal it.

**Match the exact process name** when it is distinctive: `pgrep -x my-worker` / `pkill -x my-worker` match the process name (comm, at most 15 characters), not the full command line, so a shell whose argv mentions it does not match. This does not help for scripts run by an interpreter, whose process name is `python3` or `bash`.

**Bracket one character of the pattern** when you must match the full command line:

```bash
ssh host 'pkill -f "[m]y-worker.py"; echo done'
ssh host 'ps -eo pid,args | grep "[n]ightly-export"'
```

The regex `[m]y-worker.py` matches the text `my-worker.py`, but the command line that contains the pattern now contains `[m]y-worker.py`, which the regex does not match. This is the old `ps | grep "[x]"` trick, and it works for `pgrep -f`, `pkill -f` and `grep` alike.

**Select, inspect, then kill** for anything destructive: list candidates with `ps -eo pid,ppid,args | grep "[p]attern"`, check that the list is what you expect, and kill those pids. A one-step `pkill -f` against a pattern you have not looked at is a guess.

## The same trap in home-made checks

The bug is not specific to pgrep. Any check that greps the process list for a word has it:

- a "busy" check that looks for a worker by searching `ps` args for a keyword, run from a script whose own command line or arguments contain that keyword, always finds itself and always says busy
- an "already running?" guard in a script that greps for its own script name finds the current invocation (and the shell that launched it) and refuses to start
- a monitoring item that counts matching processes counts the agent's own check command

Each produces a plausible answer - "still running", "already running", "1 process" - which is why it survives testing. When a pattern-based process check is written, test it once in the exact way it will be invoked (through the same ssh, cron or wrapper), with the target process **not** running. That negative case is where self-matching shows; running it interactively in a terminal hides it, because there the pattern is not in any parent's argv.

## Recognising it after the fact

- ssh exit code 255 with no output, immediately after a command containing `pkill -f` or `kill $(pgrep -f ...)`
- a remote command sequence that stops exactly at the kill step, while the next step never produced output
- a wait loop or guard whose verdict never changes, even after the process is confirmed gone with a pid-based check
- the match list (`pgrep -af PATTERN`) showing a `bash -c` or `sh -c` line that contains your own command
