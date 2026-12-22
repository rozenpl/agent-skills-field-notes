---
name: git-snapshot-stale-index-copy
description: "Diagnose stale blobs in a Git snapshot built with GIT_INDEX_FILE, git add and git write-tree. Use when a temporary index copy produces the old contents of a same-size edit made in the same timestamp tick, even though Git reports success."
---

# A Git snapshot built from an index copy can take an old blob

Sign: `git add -A` and `git write-tree` succeeded, but the tree holds the old bytes of a file. It happens when the size is
the same and the metadata match, in particular after an edit in the same timestamp tick as the index update. Check the
content of the tree that was created (`git show <tree>:<path>`), not only the exit code or the working file.

Git normally skips re-reading a file whose saved stat data match. It checks entries that are too fresh (*racily clean*)
again: those whose file time is not older than the index time. An ordinary `cp` gives the copy a new modification time.
An entry that used to be too fresh for this optimisation can then look old and reliable, and Git does not re-read the
file. For a temporary copy keep the index's original modification time (`cp -p`), then run `git add -A` and
`git write-tree` with `GIT_INDEX_FILE` pointing to the copy. Do not change the working index. Do not assume a universal
timestamp precision: it depends on the Git build and the file system.

The [synthetic control](references/check.py) puts the index and the file into one chosen tick, then changes the bytes
without changing the size and restores the file's `mtime`. In the control commands `core.trustctime=false` removes the
effect of the `ctime` change caused by setting `mtime`; it is not a setting for normal work. The ordinary copy must give
the old blob, the copy with the preserved time the new one. If the ordinary copy already gives the new blob, the test did
not reproduce the trap in this environment: one correct tree from `cp -p` does not prove the mechanism.

## Control that the index is unchanged: all bytes, not one entry

A weak control compares the hash of one old index entry with the hash of the new working file and calls this a check that
the index is unchanged. It compares different objects and notices no other change of the index. Save the bytes of the
original index before working with copies and compare them afterwards (`cmp` of the saved copy and the current index).
Check the result of the snapshot separately, by the blob content in each tree built (`git show <tree>:<path>`), not by the
exit code.

Sign of a weak control: the claim "the source was not touched" rests on one entry, or on a comparison of objects of
different kinds (index entries and a working file).
