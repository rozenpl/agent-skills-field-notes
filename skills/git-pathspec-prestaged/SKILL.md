---
name: git-pathspec-prestaged
description: "Excluding a pathspec in git add -A does not unstage files already in the index, so a commit without paths still commits them. Use when an auto-commit script must keep certain files out, when the check with an untracked file is green but a staged file leaks in, or when a glob reset misses nested paths that a plain pathspec covers."
---

# An excluding pathspec does not unstage what is already in the index

In an auto-commit, the excluding pathspec in `git add -A -- . ':!<pattern>'` does not unstage files that were already in
the index: a following `git commit` without paths commits them, even though the usual check with an untracked file is
green.

## The right way

Before such a commit, return the excluded index paths to HEAD: `git reset -q HEAD -- <pathspec>`. The working files stay
as they are. If the command fails, do not commit.

Unstaging must have the same meaning as the exclusion: reset with the same pathspec that you excluded in `add`, without
the `:!` prefix. A plain pathspec (no glob magic) such as `dir` covers the directory with everything in it, and its
asterisk crosses `/`. In `:(glob)` an asterisk does not cross `/`: `dir/*` resets only direct children, and a nested file
stays in the index and goes into the commit. A trailing `/**` covers any depth in glob mode. Reset an exact file by its
exact path.

## Verification

Use a synthetic scenario with paths staged in advance: an excluded top-level file, an excluded file nested more than one
level deep, and as positive controls a file of the same name in a similar directory and a file that must stay. After the
reset `git diff --cached --name-only` must show only allowed paths; a nested excluded path in that list is a pattern
error (a glob without `/**`, or a reset with a pathspec other than the one excluded). Then compare the actual commit tree
and the contents of the files on disk.
