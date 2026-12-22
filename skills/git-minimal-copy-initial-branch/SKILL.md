---
name: git-minimal-copy-initial-branch
description: "A CI check that builds a minimal Git object copy fails with code 128 (ambiguous argument) or a suspiciously empty diff on main...HEAD although the working copy passes. Use when pack-objects transferred objects but refs/heads/main is missing, when init.defaultBranch decides whether main exists, or when a positive control must prove the base by an independently known SHA and merge-base."
---

# A minimal copy for a check needs an explicit base branch

A `main...HEAD` check passes in the working copy and fails with code 128 in a minimal Git copy: the objects were
transferred, the ref names were not.

- `pack-objects` transfers objects, not refs. After `init`, `index-pack` and `update-ref HEAD`, check HEAD and
  `refs/heads/main` separately.
- `update-ref` through the symbolic HEAD writes the commit to the initial branch. With `init.defaultBranch=master` there
  is no `main` branch; with `init.defaultBranch=main` it points to HEAD, and the green diff is empty. The same set of
  objects therefore gives code 128 (master) or code 0 with an empty diff (main).
- Fix: create the ref explicitly, `git update-ref refs/heads/main <base-sha>`, and do not rely on the machine's settings.
- A positive control uses an independently known base SHA and checks the merge-base, not only exit code 0.

Sign: an "ambiguous argument" error, or a suspiciously empty diff, after the way objects are transferred has changed.
