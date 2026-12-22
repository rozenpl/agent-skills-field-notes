---
name: android-room-column-added-test-fallout
description: "Adding a column to a Room/SQLite table turns green tests red: pinned column sets, cross-version SELECT * copies, hard-coded schema version literals. Fix each contact without weakening comparisons."
---

# Fix test fallout after adding a database column

A new column breaks three kinds of existing tests. Fix each by making the test describe the new truth, never by shrinking what it compares.

## 1. Pinned column sets (names compared with the real dump schema)

- Add the new names to the expected set and add a row-by-row value check for them.
- Derive the expected value from the product: entity defaults, or what the restore/import code actually writes. An expectation invented to make the test pass hides a wrong default.

## 2. Cross-version copy `INSERT INTO target SELECT * FROM source`

- It breaks whenever the source table is wider than the target, because `*` maps by position.
- Replace it with an explicit column list taken from the machine-readable description of the old schema (for Room: `entities[].fields[].columnName` in the exported schema JSON), not from memory. This keeps the copy correct for the old shape and fails loudly if the list drifts.

## 3. Expected schema version literals in migration tests

- They go stale on every version bump. Update the expectation to the new version.
- Leave the old schema file, old version number and legacy database fixture alone: the test is meant to open exactly that old database.

## Recognizing a wrong fix

- A column removed from the comparison, `SELECT * ... LIMIT`, an assertion loosened to "not empty", or the legacy fixture edited to match the new schema: each makes the test pass by checking less. Revert and fix the expectation instead.
