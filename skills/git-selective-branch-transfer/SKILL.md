---
name: git-selective-branch-transfer
description: "Transfer a branch's changes into main selectively using three-dot diff, avoiding false deletions of files added to main after the branch diverged. Use when bringing a feature branch to main on top of a moved-ahead main without a full merge."
---

# Selective branch transfer without foreign deletions

When a branch must be brought to main selectively — on top of a main that has moved ahead since the branch diverged — a naive whole-tree checkout deletes files that main added after the split point. Use three-dot diff to transfer only what the branch actually contributes.

## The trap

`git diff main branch` (two-dot) shows every difference between the two tips, including files that main added after the branch diverged. Transferring the branch's entire tree (`git checkout branch -- .` after clearing the tree, `git read-tree -u --reset branch`, or copying the files over) overwrites main's newer files, and a full-tree replacement deletes anything main added that the branch does not have. The result looks like a clean transfer but silently erases main's post-divergence work.

## Correct procedure

1. **See what the branch actually carries** with three-dot diff:
   ```
   git diff main...branch
   ```
   This shows changes from the merge-base, i.e. what the branch introduces relative to the common ancestor. This is the real payload.

2. **Check whether main changed the same paths after divergence**. Confirm a single merge base and a
   successful read; compare that exact base with the current target:
   ```
   git diff <confirmed-base> main -- <paths>
   ```
   Compare all affected paths, including both sides of renames and paths removed by the source. If the target
   changed any affected path, stop the automatic transfer and reconcile it explicitly.

3. **Transfer only the branch's paths**:
   ```
   git checkout branch -- <only these paths>
   ```
   Never replace the whole tree. Handle additions, modifications, deletions and renames as explicit operations
   against the recorded target, starting from a clean working copy. Path checkout does not apply deletions: remove
   files that the branch deleted with `git rm`.

4. **Verify the entire resulting delta relative to the recorded target**. Check paths, bytes and modes in the
   intended changes, and prove there is no tracked or untracked change outside scope. In tests, include a
   pre-existing out-of-scope file modified only on the target. It must survive byte-for-byte.

## A clean branch for the pull request instead of a merge

When a branch has accumulated unrelated commits (diagnostics, someone else's edits), build a clean branch instead of
merging the old one.

1. Save the current branch under a backup name (`git branch <backup> <current>`); do not push the backup.
2. Fetch, then create the clean branch from the current `origin/main`.
3. Transfer only the needed commits (`git cherry-pick`), checking with `git show --stat` that each contains only the
   expected files.
4. Check the result: the old tip is not an ancestor of the new one (`git merge-base --is-ancestor <old> HEAD` returns
   1), the `main...HEAD` diff contains only the expected files, and `git diff --check` is empty.
5. No `push --force` over a branch that others use and no `reset --hard` on uncommitted work.

## Two-dot vs three-dot

| Command | Shows | Danger |
|---------|-------|--------|
| `git diff main branch` | All differences between tips | False "deletions" of main's newer files |
| `git diff main...branch` | What branch adds since merge-base | Safe view of the branch's real payload |

## Recognition signs

- After transfer, files that existed in main before the transfer are missing.
- `git diff main branch` shows many "deleted" lines that you never wrote.
- A merge would have been clean, but a manual transfer introduced unexpected deletions.
- The pull request shows files of other tasks because the old branch tip is an ancestor of the new one.

## Why this works

Three-dot diff isolates the branch's contribution from main's independent progress. By transferring only the paths the branch changed, main's post-divergence additions survive untouched. When main did not touch those paths after the split, the result is the same as a merge would give.

## Two merge bases are not one three-dot base

After a criss-cross merge there can be several best common ancestors, and three-dot diff silently picks one of them. A
transfer computed from an arbitrary base can restore a line that was reverted. Run
`git merge-base --all <branch> <target>` first. With more than one base do not transfer paths automatically: use an
ordinary merge, which builds a virtual base, or compare the result with the tree printed by
`git merge-tree --write-tree <target> <branch>` (Git 2.38 or newer).

## A merge that timed out: establish the state first

If a wrapper killed `git merge`, Git may have left HEAD unchanged, left a conflict, or already written the merge commit.
Make sure the process has ended, then compare the previous and the current HEAD, its parents, the index and the working
tree. The absence of `MERGE_HEAD` or `index.lock` does not prove that the merge was cancelled. Do not repeat the merge
and do not reset until the state is known; for a real conflict `git merge --abort` restores the previous state.
