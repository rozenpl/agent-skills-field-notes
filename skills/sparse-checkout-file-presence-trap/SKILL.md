---
name: sparse-checkout-file-presence-trap
description: "Verify file presence in a repository with sparse checkout or skip-worktree: ls of the working tree lies, git ls-files and git cat-file tell the truth. Use when a review or check concludes that a file or directory is missing but git knows about it, when a link in a plan points to a path that does not appear in ls, when a full test run fails on tracked files the sparse checkout never materialized, or when skip-worktree hides files from the working tree."
---

# File presence with sparse checkout or skip-worktree

A repository with `core.sparseCheckout` enabled or files marked `skip-worktree` does not have
every tracked file in the working tree. An `ls` of the working directory reports what is
**checked out**, not what is **tracked**. A plan that references a file by path, a review that
checks whether a solution exists, or a search that looks for a keyword — all of them lie when
the working tree is incomplete.

## The trap

A reviewer reports "the solution file is missing" because `ls solutions/` returns nothing.
The file is tracked in git and reachable by `git ls-files` or `git cat-file -e`, but the
sparse checkout did not bring it into the working tree. The plan's link is valid; the
working tree is incomplete.

The same trap appears with `skip-worktree`: a file is marked to stay at the index version
and not be updated in the working tree. It exists in git but may be absent or stale on disk.

## How to check presence correctly

Do not rely on `ls` or filesystem checks alone. Use git object queries:

```bash
# Does git know about this path?
git ls-files --error-unmatch <path>

# Does the object exist in the current commit?
git cat-file -e HEAD:<path>

# Show the file content from git, bypassing the working tree
git show HEAD:<path>
```

These commands work regardless of sparse checkout or skip-worktree settings. They query the
index or the commit tree, not the working directory.

## How to recognize the trap

- A review or check says "file not found" but `git ls-files <path>` shows the path.
- A plan references a file by path, but `ls` of that directory is empty or missing.
- The repository has `core.sparseCheckout` enabled or files marked `skip-worktree`.

## Materialise only the files you need

A sparse profile and the index flag skip-worktree are related but different: `git ls-files -v` shows the flag as `S`.
In such a copy the files are absent on disk although `git ls-tree HEAD` shows them and `git status` is clean.

- With a sparse profile use `git sparse-checkout add <directory>`; it extends the existing list. In cone mode it takes
  directories from the repository root, not files. For a file it fails with "is not a directory"; add the parent
  directory. `--skip-checks` only disables the check, it does not select a single file. In non-cone mode pass quoted
  patterns such as `'/tests/check_example.py'`.
- With a manually set flag run `git update-index --no-skip-worktree <path>` first. If the file exists on disk, look at
  `git diff -- <path>` and copy the file aside when it differs: while the flag was set, `git status` did not show local
  edits, and `git checkout -- <path>` overwrites them without asking. Only then run `git checkout -- <path>`.
  `fatal: Unable to mark file` means that the index has no such path: check the name with `git ls-files`.
- Do this in your own working copy. Before and after, look at `git sparse-checkout list` and `git status --short`: old
  paths stay, the new ones appear, and nothing else changes.
- To turn sparseness off completely use `git sparse-checkout disable`. In a partial clone this downloads the missing
  objects.

## A red test run on never-materialized files is the environment, not a regression

A full test run in a sparse working copy can fail with dozens of errors -
`FileNotFoundError` on files that `git ls-tree HEAD` shows as tracked. The checkout never materialized them; the
tests read paths the working tree does not have, and none of them are files the change touched.

- Recognition: a file absent on disk while `git ls-tree HEAD <path>` (or `git cat-file -e HEAD:<path>`) shows it,
  with a clean `git status`. Mass identical `FileNotFoundError`s in other people's tests after your own change are
  almost always this, not a regression.
- Treatment: `git sparse-checkout add <directory>` for the missing directories, then rerun only the failed tests
  (`--tests` / `--only` selectors). If they pass, the cause was the environment; do not "fix" the tests.

## A full run next to a sparse working copy

When a check needs all files, leave the sparse copy as it is and run in a separate tree.

**The check does not need Git metadata.** Unpack the commit into a new empty directory:

```
mkdir <run-dir>
git archive <commit> | tar -x -C <run-dir>
```

**The check reads history, the index or refs.** Use a temporary worktree:

```
git worktree add --detach <run-dir> <commit>
git -C <run-dir> sparse-checkout disable
```

A new worktree can inherit the sparseness of the copy it was added from. Current Git versions keep these settings per
worktree (`extensions.worktreeConfig`); with an old version `sparse-checkout disable` can change the shared configuration.
Check `git config --get extensions.worktreeConfig` first, and look at the original copy afterwards.

- Confirm the revision with `git -C <run-dir> rev-parse HEAD`.
- Before `git worktree remove`, save the logs and reports. Look at untracked and at ignored files:
  `git ls-files --others --exclude-standard` and `git ls-files --others --ignored --exclude-standard`. `remove --force`
  deletes them without asking.
- Recognition of an incomplete tree: `git ls-files` shows many more files than the disk has, while `git status` is clean.

## Check the unpacked tree, do not assume it

`git archive` is not a byte copy of the commit: it honours `.gitattributes`. `export-ignore` drops paths from the archive
and `export-subst` rewrites the content of marked files. Neither shows up in the exit code.

- List the inputs that the check really reads: test files, the runner configuration, fixtures, imported modules.
- Compare each with the commit: `git hash-object --no-filters -- <file>` must equal `git rev-parse <commit>:<path>` (run
  both in the original repository). Plain `git hash-object` applies filters and can hide a CRLF difference. A blob hash
  says nothing about the file mode; compare the executable bit with `git ls-tree <commit> -- <path>`.
- For a symlink (mode `120000`) compare `readlink` with `git cat-file blob`, and do not follow links that lead outside the
  unpacked tree.
- `git show <commit>:<path> > <path>` restores the content but not the executable bit.
- When you count files with non-ASCII names, use `git -c core.quotepath=false ls-tree -r --name-only <commit>` or `-z`.

## Completion conditions

- File presence is verified by `git ls-files` or `git cat-file`, not by `ls`.
- The review or check conclusion matches what git knows, not what the working tree shows.
- A test failure blamed on missing files is first checked against `git ls-tree HEAD` and fixed with
  `git sparse-checkout add`, not treated as a regression.
