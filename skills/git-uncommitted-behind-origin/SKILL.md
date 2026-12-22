---
name: git-uncommitted-behind-origin
description: Diagnose a sandbox worktree that shows uncommitted changes and a HEAD behind origin at the same time. Use before "fixing" or resetting such a state, because it is usually not lost work but a past session's edits already merged into origin. Covers why the two signals coexist, comparing tracked and untracked files against origin separately, and why reset --hard still needs a full backup and explicit sign-off even when content matches.
---

# Uncommitted changes and a HEAD behind origin are usually not lost work

## Short version

When a sandbox checkout shows uncommitted changes **and** a HEAD behind `origin` at the same
time, do not conclude that work was lost or that the branch diverged. The common cause is a
past session that committed and pushed its edits while the local worktree was left carrying
the same edits as uncommitted changes, and the local branch was never advanced. `reset --hard`
is a destructive action, not the first step: run it only after the state is fully saved
and the owner of the working copy has agreed.

## Why the two signals appear together

A sandbox is often shared across sessions. Each session may edit the worktree and push its
result, but a session is not required to leave the worktree clean or to fast-forward the local
branch. The next session then sees two things at once:

- uncommitted changes - the working tree and index still hold content from earlier edits;
- HEAD behind `origin` - the same edits were already pushed by an earlier session, so the local
  branch lags the remote.

The two facts are not evidence of divergence; they are the same edits seen from two places.
Treating them as a merge conflict or a lost commit leads to a reset that throws away nothing
important - but only a line-by-line comparison proves that, so never skip it.

## Steps

1. **Capture the full state first.** `git status --porcelain=v1`, `git fetch origin`,
   `git log --oneline origin/main..HEAD` (local-only commits) and
   `git log --oneline HEAD..origin/main` (how far behind). The criterion is that modified and
   untracked files, local commits, and the lag are each visible separately.

2. **Compare each file against origin, separately for the worktree, the index and untracked
   files.** `git diff origin/main -- <file>` shows the worktree (including staged) against
   `origin/main` for tracked files only - it does not compare untracked files at all. So:

   - for an untracked file, read its content and compare it against the target revision
     (`git show origin/main:<path>`; if absent there, the file is new and has no counterpart
     in origin);
   - capture the staged state separately (`git diff --cached origin/main -- <file>`).

   The criterion is that for every file - tracked and untracked - you know whether its content
   matches `origin/main`.

   Why the split matters: the worktree, the index and the untracked set are three distinct
   stores, and one diff answers only one of them. An untracked file silently evades the tracked
   diff, which is the most common way to miss a real difference.

3. **If it matches, ask before cleaning up.** Even a full match is not a
   licence to run `reset --hard`. A reset is destructive, so save the state completely before
   any reset is even proposed. Note that `git stash push --include-untracked` does **not**
   preserve local commits or ignored files, so a stash alone is not enough: keep a ref to the
   old HEAD (`git branch backup-<date> HEAD` or a tag), copies of the ignored/untracked files
   that matter, and the index. Verify the backup succeeded: the branch or tag points at the old
   HEAD, and the file copies and index are present.

## Done when

- the divergence is explained (same edits, or a genuine foreign change);
- on a match, the state is saved completely (HEAD, index, ignored/untracked) and a reset is run
  only with the owner's agreement;
- on a genuine difference, nothing is discarded and the cause is investigated.

## A working file that matches no commit

Sometimes the file on the node is not a revision of the tracked file at all: it was edited outside git, so it
corresponds to no commit and to no known revision. It is a mixture of an older revision and edits that exist only
in that file.

- The committed version is the source of truth, not the file lying on the node. A file that matches no commit
  cannot be the base of a rewrite, a compression or a merge.
- Compare the sizes of the working file and of the target commit (`wc -c` on the file, `git show <rev>:<path> | wc -c`)
  and diff the working file against the commit. The difference then splits into two parts - an older revision and
  the out-of-git edits - and both parts have to be carried over deliberately.
- Take the base from the committed version, move the intended change into it, verify the result, and publish that.
  Publishing the working file as it lies reproduces the out-of-git edits untested.
- Recognise it: the file matches no commit in the log, its size differs from the last revision in both directions
  over time, or it contains an edit that no commit explains.

## Commits made on a detached HEAD

After a rebase or checkout you can sit on a detached HEAD and commit there. Pushing the branch
then ships it without those commits, and the work is found only in the reflog.

- Before a commit and before a push run `git symbolic-ref -q --short HEAD`: it must print the branch name.
  Empty output means the HEAD is detached.
- Recovery: `git switch <branch>`, then `git cherry-pick` the lost commits found in `git reflog`.
- In automation, build this check into the script that commits or pushes.
- Recognise it: `git status` says "HEAD detached at", `git log <branch>` lacks the fresh commit, `git reflog` has it.
