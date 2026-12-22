---
name: full-file-replace-lost-update
description: "Two writers that read a whole JSON (or other) file and replace it: an atomic rename prevents a torn write, not a lost update. Reproduce without sleep, threads or live services by calling the second real write path from the first path's external-notification stub, strictly between its read and its snapshot publish, and assert the confirmed field survived. Use when sequential tests are green but a manual mark disappears after a background walk, or when a confirmed field vanishes while the file stays well-formed."
---

# Lost update under a whole-file replace

## Recognition

Two handlers each read the entire file, change their own fields, and replace the file as a whole.
An atomic rename (write to a sibling, then `os.replace` / `rename`) keeps the file well-formed:
readers never see a partial JSON. It does not keep a field that another writer confirmed in between.

Signs:

- Two sequential tests that each write alone are green.
- A manual mark is on disk during a background walk and gone after the walk finishes.
- A command confirms a field, then the walk publishes its older snapshot; the file is still valid
  JSON, the confirmed field is missing.

The same snapshot race exists for an editor that loads a whole database record and later saves it. This skill
covers the file form and a deterministic test for it.

## Why the rename is not enough

The first writer holds a snapshot from its read. The second writer finishes a real write path and
the field is on disk. The first writer then replaces the file with the snapshot it already holds.
The rename is atomic, so the lost field is not a crash artefact and not a torn write.

A lock around each helper instance does not help across two instances. Sleep and thread scheduling
do not make the interleaving reliable.

## Deterministic interleaving

Find an external call (a notification or another callback) that the first path already makes after it has
the snapshot and before it publishes. The stub of that call is the test seam. In the fixed code this call belongs
**outside** the critical section.

1. Point both paths at a temporary file, not at live state.
2. In the stub of that external call, invoke the **second real write path** of the same program
   (not a hand-written JSON dump). The first path has already read; it has not yet replaced.
3. Inside the stub, assert the confirmation and the bytes on disk (the mark is present).
4. Return; the first path publishes its snapshot.
5. After return, assert the bytes the walk saved and the end state: the confirmed field must
   still be present. If it is gone, the replace lost the update.

The order is the call graph, so the test needs no threads, no sleep, no live services and no
retries. Sequential tests remain as a baseline; they do not cover the window.

On the unfixed code the mark is on disk in the stub and missing after the walk: that is the bug.
The fixed code must keep the mark through the same stub, for example by re-reading the file under a lock shared by
both writers and changing only its own fields.

## What not to do

- Do not treat a green pair of sequential tests as proof that two writers are safe.
- Do not add `sleep` or a live background service to "make the race appear".
- Do not stub the second write as a direct file dump that bypasses the real write path.
- Do not take a well-formed JSON after the walk as proof that confirmed fields survived.

## Why this works

The first path already calls out after the read. Driving the second real writer from that call
places the conflicting write in the only window that matters, on every run, without depending on
the scheduler. The assertions split "B landed" from "A kept B", so a lost update cannot hide
behind a torn-write check.
