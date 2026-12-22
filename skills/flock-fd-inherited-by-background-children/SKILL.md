---
name: flock-fd-inherited-by-background-children
description: "Diagnose inherited flock descriptors, deadlocks on independent opens, and advisory locks that were inspected but not held. Use synthetic children to verify descriptor lifetime. A lock alone does not authorize deletion or prove object identity."
---

# flock fd inheritance kills the next run

A shell descriptor opened for `flock` can be inherited by child processes, including those started with `&`, `nohup`, or `setsid`. Without an explicit unlock, the flock lasts until **all** copies of that open file description are closed. A background process can keep it held after the script exits.

## The trap

Example fragment for a private temporary fixture (`fixture_dir` is its already created directory; `some-long-process` is a fake):

```bash
#!/usr/bin/env bash
exec 9>>"$fixture_dir/fixture.lock"
flock 9

# ... do work ...

nohup some-long-process &   # inherits fd 9
exit                         # script ends, flock 9 closes in this process
                             # but nohup child still holds fd 9 → lock stays held
```

`nohup` and `setsid` do **not** close inherited file descriptors. The child keeps fd 9 open for its entire lifetime.

## Fix

Close the lock fd in every background launch line:

```bash
nohup some-long-process </dev/null 9>&- &
```

The `9>&-` closes fd 9 for that command only. Apply this to **every** background launch, including intermediate shells:

```bash
nohup bash -c 'inner-script' </dev/null 9>&- &
```

Generated heredoc scripts also inherit: if the heredoc body launches anything in the background, that launch needs `9>&-` too.

## Verification without real devices

To prove the fix works without a real emulator or long process:

1. The launching subshell holds fd 9 on a fake lock file.
2. The "background process" is a fake script that writes `ls -l /proc/$$/fd` to a log.
3. The test fails if the lock file name appears among the child's file descriptors.

## Foreground adb also leaks the fd: fork-server

A **foreground** command can keep the lock alive too. `timeout adb wait-for-device` run while the lock fd is open starts the adb server via `fork-server` when no server is running, and that forked server **inherits the lock fd** and outlives the script. The next run of the locking script then hangs on `flock` even though nothing was launched with `nohup`/`setsid`.

Close the descriptor on the external tool's launch (`adb wait-for-device 9>&-`), even when the command appears to
run in the foreground.

Verify with a synthetic foreground launcher that forks a short-lived child in a private fixture. Observe the
descriptors of the child the fixture itself created. Check that the old launch leaks the fixture lock into the
child and that the corrected launch does not. Do not start or stop a real server or device for this check.

## Additional traps

- **Environment leakage**: bind the launcher to the fake tool in an isolated fixture and fail before launch if it resolves outside the fixture. Do not let a test fall back to a real device tool.
- **Timeout wrapping**: wrap the whole test in `timeout` so that a hang becomes a FAIL instead of an indefinite wait.
- **Empty device lists**: assert against a fake transport that missing or ambiguous identity causes no stop request. An empty list or a matching name is not proof of ownership.

## Never delete a lock file to get past a lock

A `flock` lock belongs to the open file descriptor, not to the file name: it disappears when the holder closes the file. Removing the file while a holder is alive does not release anything. The next run creates a new file under the same name, takes a lock on it and both processes believe they own the resource (for example one emulator). A cleanup step such as `rm lockfile` in a wrapper script is therefore a defect.

- Take the lock the way the other users of that resource do: `exec 11>>"$LOCK"; flock 11` (append mode, so the file is not truncated or replaced), or through the shared wrapper. Open without `O_TRUNC` (`O_RDWR|O_CREAT`). Recreating the file to "clear" a lock is the same defect as deleting it.
- A hung run is diagnosed by finding the holder (`fuser`/`lsof` on the lock file, `/proc/*/fd`), not by deleting the file. Remove the `rm` and put nothing in its place.

## A long wait on a shared lock needs the order of ownership, not a bigger timeout

A second reason a run waits forever is not an inherited descriptor but the order in which two holders
wait for each other: one side takes a local state lock and then waits for a remote resolution that is
only released by a process that itself waits for that local lock. Neither side can move, and each
side looks like a slow dependency.

- Before turning a wait into a long timeout, write down the order: who releases the remote
  resolution, who takes the local state lock, and which of the two happens first. A timeout without
  that order hides a deadlock instead of fixing it.
- Prove both directions. If one side holds the local lock while waiting for the remote side, and the
  remote side releases only after acquiring the local lock, the cycle exists - each direction has to
  be checked, because a cycle needs both.
- When the order cannot be established, keep the wait short and report the ambiguity as a blocker
  with the two waiting paths named. Do not silence it by raising the limit.
- The same rule applies to a shared command that saves state under a lock: the lock protecting the
  state must not be held while waiting for the very process that has to write that state.

## Inspecting is not holding an advisory lock

A cleanup that tests whether a lock file is busy and then, in a second command (often a second SSH call), removes the
directory races cooperating users: work can acquire the same lock between the two. Hold the lock across the whole
check-and-remove step; occupied, waiting or unknown means no removal.
This lock is not permission to delete and does not prevent a writer outside its protocol from replacing a path,
ancestor or object.

`/proc/locks` has three traps:

1. A waiter line contains `->`. That is occupancy. Treating it as free deletes under a process that is already queued.
2. Match `maj:min:ino` in full, not the inode alone. Inode numbers are reused after unlink; an inode-only match hits
   a stranger's lock and looks like a live holder that is not there.
3. The recorded holder can be dead while a child still has the descriptor. Then there is no "holds" line, but there
   is a waiter. A synthetic fixture can model this with a temporary lock: the child keeps the fd,
   the parent exits, a third test process waits with a deadline.

Proof of the cooperative lock in a synthetic fixture: try a non-blocking `flock` on a **second** independent open
of the temporary file. It must report busy while the first still holds. This proves neither authorization nor that
an object is safe to remove.

Do not pass the lock fd to unrelated background work — that is the inheritance trap above.

## A second exclusive lock in the same process waits for itself

`flock(2)` belongs to the **open file description**, not to the process and not to the file name. Two independent
opens of the same file in one process create different open file descriptions, so the second `LOCK_EX` is a second,
independent lock request - and the process holding the first one waits for itself forever.

This is not the inheritance trap above: no background child is involved, both descriptors live in one process.

- **Do not take the lock again in code that already runs under it.** Pass the holder down, or rely on the caller's
  lock instead of re-locking the same file. A helper that "just makes sure" is locked is the deadlock.
- **A test must fail, not hang.** Use a short-lived fixture under a supervisor with a hard deadline, or use a
  non-blocking contender. Treat a deadline as failure, not success;
  a raised timeout in the test hides the deadlock behind a slow test. Positive control: a second open of the same
  file sees the lock busy, and after the holder returns the lock can be taken again - and the lock file is not
  deleted to get there.

How to recognise it: the stack sits on `flock`/`LOCK_EX` inside a function that was called from the holder of the
same lock file; `lslocks` may show one pid as both owner and blocker. Do not repeat a live operation to diagnose it.

When the real design has two independent participants, model them as two: start both with a barrier before the
acquisition and with separate opens of the file, wait for both with a deadline, and check the number of effects each
of them produced.

## Two locks under one name

In Python a later definition at module level replaces an earlier one. If two code paths use a context manager with the
same name, a new `def` can silently move the old calls to a different lock. In a review search for all definitions and
all uses in the whole module, not only in the diff. Prove with two temporary files that taking lock A blocks only
another A while B stays available, then swap the roles.

## A shared resource on NFS needs a check from two clients

A lock file in a client's local directory does not protect a shared directory. Both clients must open the same stable
lock file on the share, and nobody deletes or replaces it after release. Test it in a scratch directory from two real
NFS clients: the first holds the lock, a non-blocking attempt from the second is refused, and after the release the
second takes it. Check the mount options too: with local locking (`nolock`, `local_lock=flock`) each client locks only
for itself, and a test with two directories on one client does not reveal this.

## The holder is the launcher: a worker re-locking waits for its own parent

The same per-open-file-description rule bites across processes: a launcher takes the resource lock and holds it
for the whole run, then starts a worker that opens the same lock file again and asks for `flock` on a new
descriptor. That request is a second, independent open file description, and it waits for its own ancestor
forever. The run "hangs" right after the scenario starts and is usually killed by a silence watchdog, which
hides the cause. This is the previous trap with the holder one level up: the parent, not the same process.

- Assign one lock owner. Prefer letting the worker take and hold the resource lock for the entire protected
  operation; the launcher neither takes that lock nor starts the protected operation itself. If a launcher
  must own the lock across several steps, keep protected work in that owner and design the coordination with
  workers explicitly. A flag, resource number, PID or an observation that the lock is busy is not proof of
  ownership and must never authorize skipping acquisition. Don't delete the lock file.
- Recognise it: the log stops on "waiting for lock ..." immediately after a scenario starts under a launcher
  that itself takes the same lock; `lslocks` or `fuser` on the lock file shows the ancestor as the holder.

### Red-green proof without real devices

Fake the external tools; the worker reaches the lock point and exits at once with its "skipped" code through a
fake interpreter, so no packages or devices are needed.

- On the old code the worker hangs on the lock. Catch the hang with the launcher's silence threshold: set the
  threshold and the test timeout deliberately below the overall limit, so the test FAILS on the old code instead
  of hanging. A test that hangs proves nothing.
- Positive control: a contender opening the same file independently cannot acquire it during the operation and
  can after release. Negative controls: a stale launch marker, wrong resource or missing holder never authorize
  protected work without its own successful lock acquisition. Check the effect, not just the message.

### Prove the lock is held during the work, not only after it

Checking the lock after the worker exits has a race: "free after exit" does not show it was held during the run.
Put a gate at a known point right after the lock (for example the dependency check): the fake tool writes a
marker file and waits for a go-ahead file with a short cap (~20 s). While the worker is alive at the gate, the
test asserts that an external `flock -n` on the same file cannot be taken, then writes the go-ahead, and after
the worker exits asserts the lock is free.

## A reported stale holder may already be gone: recheck before acting

A report of a stale holder describes the time it was written. Recheck liveness, ownership and waiters with
read-only commands. If the holder is gone, do not signal or recreate anything; check the documented
postcondition of the interrupted work. A wrapper timeout does not establish what happened to its remote child.

Stop only a process that you have identified as yours, preferably through its supervisor (`systemctl stop`, the job
handle). A PID file or a name alone is not sufficient: PIDs can be stale or reused, so compare the start time and the
command line first. If you cannot verify whose process it is, do not signal it.
