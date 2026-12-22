---
name: search-quality-measurement-ground-truth
description: "Measuring the answer quality of a search tool without fitting the measurement to the result: fix the ground-truth answer locations from the source before the run, take questions from real session logs but the reference from the source, use a relative path as the hit marker instead of a basename, and refuse to report a green result on an empty index. Use when asked to measure how well a documentation or notes search finds the right place, or when a measurement script reports suspiciously perfect hit rates."
---

# Measuring search quality against a fixed ground truth

A measurement of "does the search find the right place" is only meaningful if the right place was fixed
independently of the search. Every shortcut that derives the truth from the search output turns the metric into a
re-statement of whatever the tool already does.

## Fix the answer location before the run, from the source

Build the list of answer-bearing files by grepping the source itself (notes, guides, document texts)
for the question's keyword, and verify the keyword is actually present. Do not derive the reference from the
search results: then the truth would be "what the search found", while the measurement must cover what the
search did not find. Fixing the reference after looking at the output is fitting the ruler to the object.

## Question from the log, reference from the source

Real questions can be harvested from actual session logs (the queries users really issued). But the answer
location is almost never recoverable from the same log: after searching, people open the files they work on,
not the note the search was supposed to find. So the link is: question text
from the log, reference file from the source, joined through the keyword.

## The hit marker is a relative path, not a basename

A basename like `SKILL.md` or `README.md` matches dozens of files. A measurement that counts a basename match as
a hit inflates the hit rate, sometimes to a meaningless 100%. The marker is the relative path inside the
source (`<area>/<name>/SKILL.md`), and a hit means the search returned that exact path.

## No live index, no measurement

If the search backend's index is empty or absent on the machine where the script runs, the measurement proves
nothing. The script must detect this and exit with a code of its own, "not measured", distinct from both success and
failure. It may print the metrics of an earlier recorded run for reference, marked "recorded run, not measured now", but
a recording never makes the current run green.

## Verify assumptions about coverage by querying, not by guessing

A source group that "should be indexed" may simply not be: for example raw files that enter the index only
through summaries derived from them. Check coverage assumptions with a direct query against the index and
record the answer; an unverified coverage assumption silently drops a whole class of questions from the metric.

## Recognition signs

- A task asking to measure search answer quality where "the right answer location" must be defined.
- A hit rate suspiciously close to 100% — check whether the marker is a basename.
- A measurement script that exits green on a machine without the index, or on the strength of an old recording.
