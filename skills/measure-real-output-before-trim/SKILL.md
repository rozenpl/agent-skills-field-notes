---
name: measure-real-output-before-trim
description: "Measure real lengths before shortening generated text. Use when notifications, reports or other produced messages must become shorter, or when an instruction file exceeds a byte limit and must be trimmed or extended without losing a rule. Covers measuring from an archive of sent messages instead of the template code, counting bytes not characters, comparing old and new rules by meaning, and testing a size check with data that really exceeds the limit."
---

# Measure real sent output before trimming a template

A task of the form "shorten the notifications / report / generated text" needs real lengths of what the system
actually produces, not an estimate from reading the template code. Code reading misses runtime data: identifiers,
counts, stack details and user content that inflate the real message far beyond the literal template.

## Before the change

1. Find where already-sent messages persist (a sent queue, an archive directory, a log with structured records).
2. Filter records by a unique phrase of the old template, so unrelated message types do not skew the numbers.
3. Extract the message field of each matching record and compute the actual length distribution (min, median, max).

These numbers are the baseline for the comparison, and they show which fields dominate the size.

## After the change

Run the same archived inputs through the new message builder and compute the same distribution. Comparing like with
like (same real inputs, old builder vs new builder) proves the trim; comparing new output against a code estimate
proves nothing.

## Why not code estimates

- A template literal is usually the smallest part; the variable payloads decide the final size.
- An acceptance check written against an estimated length passes or fails for the wrong reason and hides regressions
  in the rare long case (the max, not the median, is usually what breaks a size limit).

If no archive of sent messages exists, say so and record the measurement gap; do not substitute a code reading as if
it were a measurement.

## An instruction file with a size limit

A living instruction file is over its byte limit, and a script checks that certain mandatory phrases are still there. Do
not cut "whatever looks long":

1. Measure bytes of the working file and of the committed version (`wc -c`, `git cat-file -s HEAD:<path>`).
2. Keep a copy of the file before the edit.
3. List every prohibition, condition and exception. The phrase check knows only its own patterns; a condition that no
   pattern covers is exactly the one a trim destroys silently.
4. Try the whole set of replacements on a copy: the check must stay green and the size must be a measured number.
5. Compare the old and the new text by meaning, one row per changed, moved or dropped condition: **was** (exact old
   wording), **became** (exact new wording, or "dropped"), **where now** (file and section). A reviewer can check such a
   table line by line.
6. Weakening or dropping a rule is a decision for whoever owns the file. If the limit cannot be met without that, report
   the excess as a number instead of deleting rules quietly.

## Adding a rule inside the byte budget

1. **Find the phrases the script requires.** If you reword one of them, change the script's pattern in the same commit.
2. **Free space only by rewording.** Compress filler words and repetitions; do not compress obligations.
3. **Count bytes, not characters.** A non-ASCII character costs two or more bytes in UTF-8, so a text that looks the same
   length can be over budget.
4. **Prove the check on a copy.** The intact copy passes; with one obligation removed the check fails and names exactly
   that obligation. Never mutate the live file.
5. **Run the tests that read the file.** Search the test suite for its name.

## A byte-limit fixture must exceed the limit inside the trimmed window

For a checker that keeps the last N lines of a log and enforces a byte limit on that tail, the test load must
exceed the byte limit already inside the kept window: with a 64 KiB limit and a 200-line window, 200 lines of
about 400 bytes each do it. A load that exceeds the limit only outside the window produces a green check no
matter what the byte limit is - the trim silently discards the evidence of the violation.

Verify the two limits independently: removing only the byte limit must turn the test red, and the line limit
alone must not turn it green.
