---
name: git-log-directory-partial-clone
description: "A pathspec that names a directory can make git log abort with code 128 in a partial clone when missing trees would be fetched from a promisor remote. Use when git log -- <directory> prints a plausible prefix then dies with 'could not read Username', when a directory inventory under-counts commits, or when a pipe hides the 128. Also use when the plain directory log exits 0 but --name-only exits 128 with 'could not fetch <sha> from promisor': the name-listing form needs blobs, and a green plain log is not completeness proof. Also when a diff against the remote refuses with 'not our ref' for a tree that exists only on an unpushed branch: the server cannot serve it, and the fix is an added ref, not a retry."
---

# Directory git log in a partial clone

A working copy cloned with filter options (partial clone, promisor remote) does not have every tree locally. A
pathspec that names a **directory** makes `git log` walk trees it does not have. Git then asks the remote for them.
On a node with no credentials and no network, the walk dies:

```
fatal: could not read Username for 'https://...'
```

Exit code 128. Lines printed before the abort look like a normal log. A count taken from that prefix is silently
low: a module that has several commits on its files can show zero events.

A pipe that ignores the producer status (`grep -c`, `wc -l`) hides the 128. The inventory then looks complete.

## What works

Check first whether a narrower question can be answered locally. Enumerate the files (from the working tree or from a listing you already
trust) and run a path-limited log **per file**:

```
git log --format=%an -- <file>
```

Check the exit status of **each** call. A single 128 means that file's count is not evidence.

Positive control: pick one file whose history you already know and compare `git log --oneline -- <file>` with the
per-file run. Negative control: a directory pathspec on the same copy that exits 128 is the instrument failing, not
an empty history.

## Why the directory form can fail

`git log -- <path>` compares trees of every commit along the path. In a clone made with `--filter=tree:0` those trees
are on the promisor remote; with `--filter=blob:none` they are normally local. The per-file form usually asks for fewer
objects, but it still reads the parent trees of the file, so it can fail for the same reason. That is why the exit
status of each call matters more than the form. The dependable cure is to fetch the missing objects with credentials
(see the backfill below) or to use a full clone.

`--full-history` does not fix this: that flag is about merge simplification, not about objects the clone never
fetched. Authorship across merges is a different procedure:
[merge-author-from-git-history](../merge-author-from-git-history/SKILL.md).

## A green plain log is not completeness proof

The plain form and the name-listing form need different objects. `git log -- <directory>` without
`--name-only` can exit 0 on the same copy where `git log --name-only -- <directory>` exits 128 with
`could not fetch <sha> from promisor` and a `lazy fetching disabled` warning. The missing object is a
**blob**: `--name-only`/`--name-status` run rename detection by default, and it compares file contents, not only
trees. Adding `--no-renames` often removes the need for blobs.
Exit 0 of the plain form therefore proves nothing about the objects the name-listing form needs; do not
read it as "the history is complete".

Backfill with the **same log**, on a node with credentials to the origin: repeat
`git log --name-only -- <directory>` there without `GIT_NO_LAZY_FETCH=1`. Git fetches the missing
promisor objects into the store as a side effect; afterwards the original command with
`GIT_NO_LAZY_FETCH=1` on the same copy exits 0. HEAD, the index and the working tree are not touched.

Do not rely on `git cat-file --batch-check` with a list of SHAs on stdin to trigger the lazy fetch: it can
hang when the fetch needs the terminal or stdin.

Recognition signs of this variant:

- directory pathspec + `--name-only`/`--name-status`, code 128, `lazy fetching disabled` warning;
- the neighbouring plain log on the same pathspec is green;
- `git rev-list --objects --missing=print -- <paths>` prints `?` for the missing objects.

A per-file walk of the **current tree** is not the full history of the directory: deleted and renamed
files are missing from it. On a merge graph keep `--full-history`; authorship across merges is
[merge-author-from-git-history](../merge-author-from-git-history/SKILL.md).

## A fresh commit reported as a bad object on push

Right after a local commit, a push or a CI trigger can refuse with `not our ref` or `bad object HEAD` although the
commit exists. Compare HEAD on the machine that made the commit with HEAD on the machine that runs the command (they may
see a shared directory at different moments), and check the object without lazy fetching:
`git --no-lazy-fetch cat-file -t HEAD` and `git --no-lazy-fetch diff --check <base>...HEAD` (Git 2.45 or newer). If both
succeed on both machines, one ordinary retry is justified. On a second refusal keep the exact errors and look for the
cause instead of retrying blindly.

## `not our ref` for a tree that only exists on an unpushed branch

The same `upload-pack: not our ref <sha>` / `unable to read tree <sha>` arrives when the tree belongs to a commit of a
working branch that was never sent to the server. A partial clone with a promisor remote fetches missing objects from
the server, and the server cannot hand over objects of a branch it does not have. A retry or a fetch cannot fix this.

- List the advertised refs with `git ls-remote <remote>`. A missing branch name does not prove the object is absent:
  a different ref may reach it. Match the reported tree to the commit and check the advertised history.
- Check reachability, not the code: `git rev-list --objects --missing=print <range>` with the return code inspected.
  A bare `rev-list --objects` fails with 128 on the first missing blob - that is normal for a blob-less clone and not
  proof of absence.
- Map a tree to its commit with `git log --format='%H %T'` (it touches neither trees nor blobs).
- If the required history exists only locally, publish it (with the maintainer's agreement) as a **new** ref, without
  `--force` and without updating existing refs. Then fetch that ref in the partial clone and rerun the original diff: a
  successful push alone does not prove that the clone can read the tree.

## Bundle transfer in a partial clone

A full `git bundle` from a partial clone can fail on a historical blob even though the current tree is available:
the promisor does not have the old object locally, and lazy fetch cannot reach it. Authentication refusal and
`not our ref` reproduce separately - diagnose them one at a time.

- If the receiver already has the parent commit, bundle only what is new:
  `git bundle create new.bundle <new-ref> ^<receiver-HEAD>`. It carries the new commits without the missing historical
  objects. If the new ref equals the receiver's HEAD there is nothing to carry, and Git refuses to create an empty bundle.
- On the receiver, verify without lazy fetch: the exact parent, the tree, and a full walk of reachable objects
  (`git --no-lazy-fetch rev-list --objects --missing=print <range>` with the return code inspected).
  `cat-file -e HEAD` does not exclude a missing historical blob.
- Negative controls: an empty promisor, an SSH refusal, and incomplete history at the receiver.

## How to recognise it

- a fresh working copy, any `git log -- <directory>` (including `--name-only` or a custom format);
- a plausible prefix, then `could not read Username`, code 128;
- a suspiciously empty count on a path that has known commits;
- a pipe that still prints a number after the producer failed;
- a green plain log next to a 128 from `--name-only` on the same pathspec (the blob variant above).
