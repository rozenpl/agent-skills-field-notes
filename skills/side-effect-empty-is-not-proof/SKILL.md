---
name: side-effect-empty-is-not-proof
description: "A tool that performs a change (merge, build, sync) and then decides based on 'nothing changed' (empty index, empty output, same hash) must first check its own return code and an independent sign of work. Empty result of someone else's operation is indistinguishable from an operation that didn't happen. Use when a merge, build, or sync tool concludes success from an empty diff or empty output."
---

# Empty result is not proof that the operation ran

A tool that performs a change (merge, build, sync) and then decides based on "nothing changed" (empty index,
empty output, same hash) is making a logical error: an empty result from another process's operation is
indistinguishable from an operation that never happened. The tool must first check its own return code and an
independent sign of work before concluding that "nothing changed" means "peaceful no-op."

## A successful build and a successful publication are different events

With an incremental mirror an interrupted run can leave a partial file that the next successful run did not create but
publishes anyway. Test it: interrupt the first run after a file with a recognisable marker appears, let the second run
succeed without writing that file, and check the bytes the consumer sees. Separately simulate a failed transfer after a
successful build: the exit code of the build must not stand in for the exit code of the copy or upload step.

Transfer into a staging area on the target file system, check the exit code, the completeness of the list and the
SHA-256, then publish by an atomic rename. That is atomic for one path only; a whole set needs an atomic pointer such as
a `current` symlink that is replaced in one step. If other writers can touch the target, serialise them with a shared
lock: a repeated check right before the rename does not close the race.

## The trap

The tool runs an operation (e.g., `git merge`, `gradle build`, `rsync`) and then checks the result:

- Empty index → "nothing to commit, success"
- Empty output → "no changes, success"
- Same hash → "already up to date, success"

But these checks conflate three distinct situations:

1. **The operation ran and there are genuinely no changes.** (Peaceful no-op.)
2. **The operation failed silently** (fatal error, "Already up to date" due to stale data, cache hit, race
   condition) and produced no output.
3. **The operation never ran** (the command was skipped, the subprocess crashed before starting, the tool
   returned early).

In cases 2 and 3, the tool concludes "success, nothing to do" when in fact the operation did not complete.
This is a false positive: the tool reports success when the work was not done.

## The fix: three outcomes instead of two

Replace the binary "changed / not changed" check with three outcomes:

1. **There are changes and they are merged/applied.** Check the return code of the operation AND an independent
   sign of work (e.g., `git rev-list --count HEAD..origin/main` > 0, a list of expected changed files, a
   build artifact with a new timestamp). Both must agree.

2. **There are genuinely no changes by an independent sign.** Only then take the peaceful no-op path. The
   independent sign must be checked BEFORE the operation, not after. For example: check `rev-list ahead`
   before merge; if it is zero, skip the merge entirely. If it is non-zero, run the merge and verify the
   result.

3. **The independent sign says changes exist, but the operation left no trace.** This is a failure: refuse
   with state preserved. Do not proceed as if the operation succeeded. Report the discrepancy: "expected
   changes but found none after operation."

## Required steps

1. **Check the independent sign before the operation.** Before running the operation, check an independent
   indicator of whether changes are expected. For git merge: `git rev-list --count HEAD..origin/main`. For
   a build: check if source files have changed since the last build. For sync: compare source and destination
   file lists.

2. **Run the operation and check its return code.** If the operation returns a non-zero exit code, treat it
   as a failure regardless of the output. Do not proceed to the "nothing changed" check.

3. **After the operation, verify the result against the independent sign.** If the independent sign said
   changes were expected, verify that the operation actually applied them. For git merge: check that the
   merge commit exists, that the branch is up to date. For a build: check that the artifact was produced.
   For sync: check that the destination matches the source.

4. **Three outcomes, not two.** Based on the independent sign and the operation result:
   - Independent sign = no changes expected → skip the operation, report "nothing to do."
   - Independent sign = changes expected, operation succeeded, result verified → report "changes applied."
   - Independent sign = changes expected, operation succeeded, but result not verified → report "failure:
     operation completed but changes not found."
   - Operation returned non-zero → report "failure: operation did not complete."

5. **Test with a live reproduction, not mocks.** The test should reproduce the defect with a real instance
   of the tool in a temp directory. Create a scenario where the operation fails before it changes anything (e.g., a
   merge refused because the histories are unrelated), and verify that the tool detects the discrepancy.

## How to recognise the pattern

- The tool runs an operation and then checks "did anything change?" to decide success.
- The check is based on the operation's own output (empty diff, empty index, same hash), not on an
  independent sign.
- The tool does not check the operation's return code before concluding "nothing changed."
- The tool conflates "the operation found no changes" with "the operation ran successfully."

## Examples

- A merge tool that runs `git merge` and then checks `git status` for a clean index. If the merge failed
  and its exit code was ignored (e.g., "refusing to merge unrelated histories"), the clean index is
  indistinguishable from a successful merge with no changes.
- A build tool that runs `gradle build` and then checks if the output directory is empty. If the build
  failed silently (e.g., due to a cache hit that returned no artifacts), the empty directory is
  indistinguishable from a successful build with no output.
- A sync tool that runs `rsync` and then checks if the destination matches the source. If rsync failed
  silently (e.g., due to a network error that was caught and ignored), the mismatch is indistinguishable
  from a sync that found no changes.

## Absence of the working copy is not proof of the merge

A check that concludes "already merged" from an empty index, an absent worktree or a missing branch makes the
same logical error in reverse: it reads the absence of an artifact as proof that an operation ran. Three states
look identical from the outside - the operation ran and produced nothing, it failed silently, it never ran - and a
fourth looks the same: it ran and succeeded, and the worktree was cleaned afterwards.

Prove the merge by identity, not by absence. Take the tip commit of the branch and ask the base whether that
exact commit is reachable from it:

```
git merge-base --is-ancestor <branch-tip> <base>
```

Exit code 0 means the commit is in the base. Exit code 1 means it is not - and an earlier success record for the same
branch says nothing, because it was about different commits. After a squash or rebase merge the original commit is never
an ancestor: compare the content or the pull request record instead. Any other exit code means the check itself failed:
treat it as "not proven", never as success.

## A compound query returns the code of its last command only

A survey built as one line - read the list, print it, count it - reports the exit status of the last command in the
pipeline. The read may have failed or returned nothing, and the line still exits 0 because the final `wc` or `head`
was happy.

- Take the exit code of every stage separately, or put each read in its own invocation: a pipeline hides the
  failure of all stages but its tail.
- Keep the previous reading next to the new one, with its date. "Empty today" is a fact only against a non-empty
  yesterday; that comparison separates a real absence from a broken read.
- Add a positive control of the survey itself: two reads that must both succeed, one of them deliberately empty.
  If the empty read and the full read give the same code and the same shape of output, the survey proves nothing.

## A CI step that skips checks still exits success

Reviewing a CI step that skips the checks by condition: the skipped run still ends in overall success. If
monitoring treats "success on HEAD" as proof that the checks ran, an empty run masks a real failure of the
real run. When reviewing such a step:

- Count the runners and the queue order. On a single runner FIFO does not let a scheduled run overtake a
  push run of the same HEAD; with a second runner it can. Permit the skip only by an already-existing
  success for the same tree, never by an in-flight run that merely started earlier.
- Check the written policy and what the status line actually reads, not only the step's code: the policy and
  the observable state decide what "success on HEAD" means.

## Duration is not execution

A duration threshold does not prove the checks executed: preparation runs before the skip decision and can
take longer than the threshold while the mandatory steps are then skipped. When reviewing such a policy, add
two fixtures with identical HEAD, status and duration above the threshold - one where the mandatory steps
actually completed, one where they were skipped after a slow preparation. If the policy input cannot tell
the two apart, add an explicit signal that the mandatory steps completed. This can be tested locally on fixtures.
