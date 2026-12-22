---
name: stale-lock-file-proof
description: "A leftover lock file (a git index.lock, an operation marker) blocks commits after an interrupted run: proving who holds it, and why \"no process found\" is not proof. Use when a lock file outlives the operation that created it, when the only evidence is an inode in a snapshot taken while our own child process was still running, when /proc entries of another user give EACCES, or when a remote node that may hold the lock is unreachable."
---

# A stale lock file: prove the holder or leave it

An interrupted operation leaves its lock file behind - an `index.lock` in a working copy is the everyday case. The
file may be empty, no process visibly owns it, and every commit fails until it is gone. Deleting it is one command and
looks harmless. Whether it is harmless depends entirely on one fact: is the operation that created it still
running somewhere.

## "No process found" is not proof

A scan of the local process table answers a narrower question than it appears to:

- A `git index.lock` is **not** a kernel lock. It does not appear in `/proc/locks`, so a "no rows" answer there says
  nothing about it - only that no `flock`/`fcntl` lock is held.
- The process may live on another machine that shares nothing but the filesystem, or in a namespace the scanner
  cannot see. An unreachable node is *unknown*, not empty.
- `EACCES` while reading `/proc/<pid>/cmdline`, `/proc/<pid>/fd` or `/proc/<pid>/ns` of another user is **incomplete
  visibility**, not evidence of freedom. The holder stays unknown; it does not become "someone else, so not ours".

Attribution therefore has to be positive, and it has to be per candidate: the lock file's `st_dev:st_ino` matched
against the open descriptors of a live process of the same user, with the process's identity recorded.

## The false inode binding

A snapshot that registers the inode "while the child process is alive" is not attribution. Our own Git child can be
alive and not yet have failed with `EEXIST` on a **foreign** lock file already present; its inode is then recorded as
the holder, and the next reader is told the lock belongs to us when it never did.

- Bind only through a descriptor the process actually holds open on that inode (`/proc/<pid>/fd/*` → `lstat`), not
  through the path name and not through a child that merely exists.
- If the descriptor check is unavailable or refused, say "ownership not established" and do not delete.
- Add a regression: a live child process that never opened the foreign lock must not be recorded as its holder.

## A zombie leader does not prove the lock is free

The `Z` state of the main thread does not mean the process holds nothing: `/proc/<pid>/cwd` and
`/proc/<pid>/fd` describe the thread group leader, and the leader can be dead (`Z`, cwd and fd empty) while a
second thread is alive and holds the lock. Probe: the leader's status shows `Z`, its cwd and fd are empty, yet
the live thread's `/proc/<pid>/task/<tid>/fd` still lists the lock. A stale lock whose holder is truly gone -
every thread dead - is stale, and a scanner that counts it as a live holder never frees the lock; but the
leader's `Z` alone does not prove the holder is gone.

- Read the state from the kernel, not from `ps` output and not from the command name. The `comm` field of
  `/proc/<pid>/stat` may contain parentheses, spaces **and newlines**, so the record can span several lines and a
  line-based greedy `sed -n 's/^.*) \(.\).*/\1/p'` can match a `) Z ` inside the name while the real state, after
  the closing parenthesis, is `S`. Nothing in the name makes that impossible; the newline only moves the tail to
  another line.
- Preferred: `/proc/<pid>/status` puts the state on its own line - `awk -F'\t' '/^State:/{print substr($2,1,1)}'`.
  The kernel escapes newlines and backslashes in the name there, so the `State:` line is unambiguous.
- If you must parse `stat`, read through EOF and parse the **whole** record at once. Find every `) ` whose
  tail matches `<state letter> <number> <number> ...` with nothing but numbers after the state, and accept the answer
  only when exactly one such position exists. Zero or several candidates mean ambiguity.
- On any ambiguity - several candidate positions, an unreadable field, an empty result - keep the refusal: the lock
  stays, ownership is unknown. An unknown state is never a release.
- Before skipping a `Z` holder, enumerate `/proc/<pid>/task/*` and read every thread's state. A live thread
  keeps the working directory and descriptors: check that thread's `cwd` and `fd` for the lock inode and
  attribute through it. Only when every thread is dead is the process gone. If the task list cannot be read
  or a thread state is unreadable, keep the refusal - ownership unknown, the lock stays - never "free": an
  empty or partial list is not proof that no live thread exists.
- Skip only a process whose every thread is dead. `D`, `T` and `t` keep the working directory and descriptors;
  `X` briefly gives a false refusal but never a false release, which is the safe direction. A `Z` leader with
  a live thread is a live holder, not a release.
- If the state file cannot be read or the parser fails, fall back to refusal. Say so in the report instead of
  treating the empty result as proof of a free lock. Do not fall back to the line-based `sed` parser.
- `condition && continue` is safe under `set -e` as well: `errexit` does not apply to the commands of an AND-list, so a
  false condition does not end the scan. Do not rewrite it as two separate commands - a bare failing test would end the
  script.

Test such a parser on synthetic processes whose names contain spaces, parentheses and a newline.

## What to do when ownership is not proven

The work does not have to stop on the lock: a fresh clone or working copy continues the task. What must not happen is a
silent deletion.

- Report the exact state: path, size and time of the file, what was checked and what each check could see, which machine
  was unreachable.
- Deleting the lock is a decision for the owner of the working copy, who should know that the holder question was left
  open. Do not present deletion as a diagnosis.
- A test that shows a permission refusal must prove it ran as the unprivileged user it claims to test; a skipped
  test is not a check, and "refused" from a privileged run proves nothing about the unprivileged path.

## Test the detector on a synthetic holder

Before "no holder found" means anything, the detector must find a holder that exists. Start your own fake process on a
temporary lock file; do not touch real locks.

- For a filter by process name use a direct shebang (`#!/usr/bin/python3`). With `#!/usr/bin/env python3` the process is
  re-executed, `comm` becomes the interpreter name, and the filter silently misses the fake.
- For detection by working directory start the fake in that directory; for detection by descriptor redirect the lock file
  to its stdin.
- Check `cat /proc/<pid>/comm` and `readlink /proc/<pid>/cwd` of the fake before you trust the result of the detector.

## How to recognise it

- A commit or merge fails on a lock file older than the current operation, and a log says that an earlier run was
  interrupted.
- The evidence for "no holder" is a scan that could not read part of the process table.
- The proposed proof cites an inode recorded at a moment when our own child process was still starting.
- A second operation on the same resource was started "because the first one is obviously dead".

## Why this holds

A lock file is a claim about mutual exclusion, and the claim is only as strong as the attribution behind it. Positive
attribution costs one scan; a wrong deletion costs a corrupt or interleaved operation that is much harder to notice
than a blocked commit. When attribution cannot be produced, the honest state is "unknown", and an unknown is handled
by continuing elsewhere and reporting, not by deleting.
