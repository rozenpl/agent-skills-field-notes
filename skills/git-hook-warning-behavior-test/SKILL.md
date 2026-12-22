---
name: git-hook-warning-behavior-test
description: "Test a warning Git hook against real commits in an isolated clone, not against the index or a subprocess mock. Use when a hook must warn about files of the actual commit, when a partial commit leaves other staged files out, and when the negative control must fail exactly on the missing warning."
---

# Test a warning hook against real commits

A requirement that says «the hook warns when the commit contains file X» speaks about the files of the
**created commit**, not the files of the worktree index. `git commit <paths>` builds the commit from a
temporary index holding only the named paths: other staged files stay out of the commit and out of what the
hook sees. A test that only runs `git add` and inspects the index, or mocks the subprocess call, cannot
observe any of this and passes while the hook misbehaves on real commits.

## Procedure

1. Prepare an isolated test copy, preferably a full clone. A linked worktree by default shares repository
   configuration and the hooks directory with the main worktree, so it is not isolation by itself. **Before the
   first commit**, determine the effective `core.hooksPath`, the actual hook file being changed and the scope of
   the relevant configuration. Prove that both the hook and the setting used to enable or disable it are isolated
   in the test copy and cannot affect the main checkout or any other worktree. If that is not true, stop and use
   a full clone or explicit per-copy isolation; do not run either the positive or the negative commit yet.
2. Build the matrix with real commits in that isolated copy:
   - an unrelated file staged but **left out** of a partial commit - the hook stays silent, and the file
     remains staged afterwards;
   - the same file **included** in the commit - the hook prints the warning to stderr, the commit succeeds
     (a warning does not block), and the file is in the tree.
3. Keep the negative control separate and honest: only after proving the isolation above, disable the hook in the
   test copy (never in the real repository or through shared configuration), confirm the commit itself still
   succeeds, and check the test fails exactly on the absence of the warning - not on a commit error or a missing
   file.
4. Assert on the warning text in stderr and on the resulting tree, not on the hook's exit code alone.

## How to recognise the trap

- The requirement talks about files of the commit, while the test only stages files or stubs the git call.
- A partial-commit case is missing from the matrix, so «staged» and «committed» are never distinguished.
- A linked worktree is treated as an isolated copy without checking the effective `core.hooksPath`, the actual
  hook file and configuration scope, so the positive run or negative control can affect another worktree.
- The negative control disables the hook in the shared repository, or the «failing» control fails for an
  unrelated reason such as a blocked commit.
