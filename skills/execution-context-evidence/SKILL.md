---
name: execution-context-evidence
description: 'Prove that something works for the party that will actually use it - a CI runner, a container, a service account, a sandbox with resource limits - and not only for you. Use when a report says "the runner can read the cache", "the image works" or "probes pass", when a check prints only an exit code and a relative path, when you verified through a copy or from your own account, when a container is probed without the limits of the real runner (memory, swap, network, user, mounts), when a test command points at the usual path while the work was done in an isolated copy, or when EDQUOT in a temporary directory looks like a regression. Covers what a context-bound check must print, why equal bytes in a copy prove nothing about access, reproducing limits, tying a result to one revision, and diagnosing quotas.'
---

# Evidence from the real execution context

A statement such as "the runner can read these files" has three parts: who reads, from which path as that reader
sees it, and what came out. A check that proves only "exit 0" proves none of them. Reviewers reject such evidence
as "not proven for the actual runner", and they are right: your account, your mount and your shell are a different
context.

## What a context-bound check prints

Make the check emit, in its own output:

1. **Verifiable identity of the actual runner** - for example `id`, and where the runner exposes them, the container
   name, image digest or host name. Not every runner shows all of them; print what it can show. Without some identity
   the output could come from anywhere.
2. **The exact path as the reader sees it** - absolute, resolved (`readlink -f`), not the relative path you typed.
3. **Bytes read and a recomputed hash** for each representative file (`wc -c`, `sha256sum`), and compare the hash
   with the expected one in the same command. Pick files from different parts of the tree, not only the first one.

Optional, when a safe and relevant control exists: a **negative case** - one path that must not be readable, or one
write that must fail. A check that cannot fail has not been shown to work (see `verification-false-negatives`). Do
not invent an unrelated unreadable path or a deliberate failed write when the runner context makes it impossible or
unsafe. The items above stay mandatory.

Exit status alone, or a "PASS" literal printed unconditionally, is not evidence.

## A copy is not access

Identical bytes in a copy that you made prove the data is intact. They do not prove the runner can reach the
original: permissions, mount points, symlink targets and user ids may differ. If the real reader cannot be
used, say so and mark that criterion "not verified in the runner context" instead of substituting the copy.

## Local green is not live restoration

A green local test run proves the state of the code, not that the live service is restored: the deployed
unit, its key, its schedule and its permissions are a different context from the working copy. Report the two
separately: local tests passed on this tree; live check not verified. Do not let local green stand in for the live
check.

## A check from your context is not a check from the target session

A criterion that names the consumer's session ("the log is readable from the user's workstation") is satisfied only
by evidence produced in that session. Running the same command from a server or from your own shell is a different
context; label it as such. If you have no access to that session, say so instead of substituting your own run.

## The check must name the object that was changed

A test command copied from a ticket or a README points at the product's usual location. When the work was done in an
isolated copy and the base does not contain the product at all, that command runs green against a different
object - or against nothing. A green run of the base says nothing about the changed copy, and zero executed
tests is not a pass.

- Establish the exact path and the exact command of the real run; confirm the object under check is the one that
  was changed (resolved path, executed test count, fresh reports).
- If the documented command does not match the real object, report the exact corrected command. Do not present an
  empty green run as a result.

## Reproduce the limits, not only the program

When probing an image, reproduce the runner's relevant limits and modes from its launch configuration. Use synthetic values in the probe. Don't copy real credentials, argument values,
or environment values from a live process. Typical omissions:

- `--memory` set but `--memory-swap` not set: Docker then allows a different swap budget, so a memory-hungry
  tool can pass in your probe and be killed in the runner;
- network mode, read-only root, `--user`, `--cpus`, `--pids-limit`, tmpfs sizes, mounted paths and their `:ro` flags;
- environment variables and the working directory.

Record only an allowlisted summary of the options needed for comparison (such as resource limits and network
mode). Omit unreviewed values, sensitive paths and free-form arguments; don't print the full command, environment,
or a shell trace. If a value cannot be reported safely, note that the comparison for it was not shown.

## Before you report

- every access claim has: identity, resolved path, bytes and hash (and a negative case where a safe one exists);
- the probe's relevant non-sensitive options match the runner's limits and modes (allowlisted summary shown);
- anything verified through a copy or a different account is labelled as such;
- criteria that cannot be shown in the runner context are listed as limitations, not hidden;
- a check that only asserts success and prints nothing identifying is reported as too weak, with the missing fields
  named.

## The checker you ran is not the checker you committed

A check run from the working copy and the check committed to the branch are two different files until their hashes
match. The commonest version: the local copy carries the fix, the committed one does not, and the commit is
reported as verified with evidence produced by a file that is not in it.

- Compare `sha256sum` of the file you executed against `git show HEAD:<path> | sha256sum`. Equal hashes are the
  evidence; a green run alone is not.
- Deploy atomically: write `<path>.new`, verify its hash, then `mv` it into place. A half-written file already in
  place fails the next reader with an error that points at the wrong cause.
- Keep the previous version beside it as the rollback until the new one has produced its evidence.
- After a rollback, re-run the check and quote the hash you rolled back to; otherwise the next report mixes two
  versions under one conclusion.

## A check whose head moved is not evidence

A verification whose start and end HEADs differ does not count: it cannot be tied to one unchanged revision.
That mismatch does not establish which files the command actually read.

1. Record the revision the check started on and the one it ended on; unequal values mean no result.
2. Do not re-run to find out why HEAD moved. Commit the final files first, then run the check once on
   that final head.

To establish what moved HEAD, look at the reflog; a concurrent build alone does not explain the change.

## A failure is confirmed on the original HEAD, with the primary log

Confirm a regression by reproducing the failure on the original HEAD and keeping the primary log of every run. A
full test run on your own machine is a separate piece of evidence, not a replacement for a run that is required in a
specific environment.

## An exhausted quota in the temporary directory: separate an environment failure from a regression

An `EDQUOT` error in the temporary directory explains a specific write failure, but a green partial run does not
remove the suspicion of a regression: the change may have increased the volume of writes or may not clean up its
temporary files. Compare the first failure, the state of the quota and the change in space consumption. Attribute
the failure to the environment when that is confirmed; otherwise the cause stays open.

- Do not repeat a red run without changing the conditions or checking the cause.
- Do not delete run directories or temporary files to free space: they may be someone else's evidence.
- Report the environment failure exactly: the error, the path, the host, the time, and what exactly hit the quota.
- After the quota is restored, record the commit, the host and a fresh full run.

Diagnose the quota, not the volume:

- `df` shows the size of the filesystem, not the user's quota: free space by `df` proves nothing about the quota.
- A single write probe lies: the remaining quota may still cover one block, the first write takes it and succeeds, which
  looks like a healthy directory. Run a series of 6-8 small writes with the exact errno (catch `OSError` and print
  `e.errno`): with an exhausted quota only the first passes and the rest fail with EDQUOT (errno 122).
- An empty or truncated report file in an existing directory is the signature of a write failure (`open` succeeds,
  there is no block for the data, `write` fails), not a read race: the parent waits for the file to appear, the file is
  created empty, and parsing trips over the emptiness.
- Look at the consumption of the specific user in the temporary directory, not at the overall `df`; fix it by freeing
  the quota through whoever administers the host, not by repeating the run.

Recognition: EDQUOT or ENOSPC on a temporary-directory path in the log, a green selective run, and a red full set
on different tests without a common cause.

## Environment variables passed to a remote launch may not arrive

A remote launcher can drop environment variables that it does not expect (for `ssh`, `SendEnv`/`AcceptEnv` decide what
passes). Before relying on a switch passed this way, print its value on the receiving side in the same shell that runs
the command, and exit with a distinct non-zero code when it is missing. Do not pass secrets on the command line.
