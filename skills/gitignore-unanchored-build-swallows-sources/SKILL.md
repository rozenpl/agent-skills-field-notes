---
name: gitignore-unanchored-build-swallows-sources
description: "A .gitignore pattern like 'build/' without a leading slash matches a directory named build at ANY depth, including a package segment inside source paths; git add then silently skips those files while git status stays clean. Use when a new source file is missing from the commit with no error, and for the check-ignore -v diagnosis plus the commit-content verification habit."
---

# Unanchored `build/` in .gitignore silently swallows source files

## What happens

A project's `.gitignore` contains `build/` (no leading slash) to exclude build output. An unanchored pattern
matches a directory named `build` at **any** depth - including a segment of a Java/Kotlin package path such as
`src/main/java/com/example/build/`. A new source file under such a path is never staged by `git add -A`, and
`git status` stays clean because ignored files are invisible. The loss is silent: no error, no warning, the
commit simply has fewer files than expected.

## Diagnosis

`git check-ignore -v <path>` prints the exact rule and the `.gitignore` file that matched:

```
.gitignore:1:build/	src/main/java/com/example/build/A.java
```

Verified on a synthetic example: a repository with `build/` in `.gitignore` and a source file
under a `.../build/` package path staged every file except that one, with `git status` clean throughout.

## What works

1. **Verify commit contents after every `git add`.** Compare `git show --stat HEAD` against the expected file
   list. Fewer files than expected - run `git check-ignore -v` on each missing path before anything else.
2. **Do not use `build` (or any ignored word) as a package or directory segment in sources** in projects whose
   `.gitignore` carries the unanchored pattern. Rename the package instead of fighting the rule.
3. When you control the `.gitignore`, prefer anchored patterns (`/build/`) that match only the root-level
   output directory.

## How to recognise

- `git add -A` ran without errors, yet a just-created file is absent from `git show --stat HEAD`.
- `git status` is clean and `git ls-files --error-unmatch <path>` says the file is not tracked.
- The missing path contains a segment that also appears as a pattern in `.gitignore` (`build`, `out`, `dist`,
  `target`, `output`).
