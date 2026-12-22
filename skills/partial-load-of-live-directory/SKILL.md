---
name: partial-load-of-live-directory
description: "Load a live data directory that also holds foreign files: keep the loader's clean contract, load the expected items one by one, list every foreign file and folder for a separate reconciliation, and never delete or rewrite them to make a batch call pass. Use when a build or import refuses to start on files the generator did not expect, or when a directory shared with documents and an external source must feed a strict loader."
---

# A strict loader meets a live directory

A loader written against a clean set - section folders and `<id>.json` files, nothing else - stops on the first
foreign file when it is pointed at the directory people actually work in. The build then does not start, and the
obvious repair (clean the directory) destroys other people's material.

## The rule

The loader's contract is not weakened and the live directory is not cleaned. Load the expected items one at a
time with the same validated loader; skip everything else and name it in the report. What to do with the foreign
entries is a separate question for the people who own them.

## Procedure

1. List the directory and classify every entry: expected item, expected container, foreign file, foreign folder.
   Record the count per class before running anything.
2. Call the existing loader once per expected item, not once for the whole directory. The item-level call exercises
   the same validation; a failure is then attributable to that item.
3. For each foreign entry write one line to the report: path, type, size or modified time, and why it is not part
   of the load. Skip it; do not move, rename, truncate or "tidy" it.
4. If a foreign entry shadows an expected name (same id, different case, an archive named like a section), stop and
   report the collision instead of choosing for the owner.
5. State in the completion line how many items were loaded, how many entries were skipped and that nothing was
   removed.

## Recognise it again

- The batch call fails on a path the generator never produces, while the per-item call passes.
- The directory contains documents, an external source folder or an archive next to the data folders.
- Someone proposes "just delete the extra files" or "relax the loader to ignore anything unknown": both hide the
  fact that the directory is shared.

## Why this works

The validated per-item path keeps the guarantee the project relies on (every loaded item passed the same check),
and the report keeps the foreign entries visible to whoever owns them. Cleaning the directory for a green build
turns a loader problem into data loss, and loosening the loader lets real corruption through unseen.
