---
name: verification-command-matches-object
description: "Verify that a backup or status verification command actually proves the object named in the row. Use when a matrix says 'confirmed' but the command lists a different object, when a summary sentence contradicts the table above it, or when two documents disagree about the same system. Also use when a green check of a different, more general limit is offered as the proof of a specific acceptance criterion, when a request count is reported as an approval count, or when a reported metric is compared with a printed field instead of with the logic that produces it."
---

# Verification command must match the object

A table row says "configuration backup confirmed". The verification command in the next column lists database dumps,
not the configuration archive. The sentence below the table says "all backups are fresh", while the table contains rows
marked "not confirmed". Accepting that one sentence would approve work not done.

## The cell must match the command

"Confirmed: yes" next to a command that lists a different object (database instead of configuration, metric instead of
restore, state file age instead of archive) is a false confirmation. The command must prove exactly the object
named in the row.

1. Read the object name in the row (database, configuration, archive).
2. Read the command in the verification column.
3. Check that the command's output would contain evidence of that exact object.
4. If the command lists a different object, the confirmation is false.

## The summary must match every row

A summary sentence "all copies are fresh" above a table that contains "not confirmed" or ages exceeding the
stated threshold is a contradiction. Read the summary against every exception row in the same table.

## Two documents about the same system must agree

One document says "confirmed: yes". Another document describing the same system says "not confirmed". The two
documents disagree on the same system. The disagreement is the evidence; do not accept either document alone.

## The run log is the list of what was actually captured

If the run log shows only database dumps, the configuration row is false even without going back to the system. The log is evidence of what was done, not of what was claimed.

## A green check of a different limit is not a green criterion

An acceptance criterion names its own object: "this file must not grow relative to the base revision". A passing
check of a different, more general limit - "the total size budget is still green" - does not close it. Each
criterion is proved by a check of exactly that criterion; a green neighbour is not a substitute.

The same trap sits inside one command line. A compile or assemble task builds the modules it was given and runs
none of their tests, so "assemble is green" says nothing about the behaviour of the changed modules; CI has to
name a test task for every touched module, and each of those tasks needs its own executed-test count. One green
scenario is not a pair of controls either: read the final summary line of the run. A line that reports zero
executed tests, a skip or no source at all is not green, whatever the exit code says.

## A count must name the event it counts

"Six confirmations" is not a fact until it names the event it counts. Six requests for confirmation are not six
approvals: a request is an outgoing event, an approval is a decision that came back. When a history is reported
in numbers, label the number with its event, and never let a request count pass as an approval count - the
summary would approve work that was never decided.

## Compare the field, not the label of the command

A metric described as "the same as in command X" is checked against the field command X prints, not against its
name. A metric can match the printed field for ordinary records and still differ for records that command X skips
(paused, expired, incomplete): for them the code falls back to another formula that the printed output never shows.

- Find the fallback branch on purpose: list the conditions that drop a record from the main path and compare the
  units of every fallback (per day against per week, bytes against megabytes).
- Recognition: the numbers agree on the happy path and diverge only on rare records; the probe used the printer as
  the oracle without listing the records the printer omits.

## How to recognize

- "Confirmed: yes" next to a command that enumerates a different object.
- A summary sentence "all fresh" while the table contains "no" or ages above the threshold.
- Two documents disagree on "yes" vs "not confirmed" for one system.
- A green check of a different, more general limit is offered as the proof of the criterion.
- A number of requests is reported as a number of approvals.

Then the verification is not done. Find the command that proves the exact object, or mark the row "not
confirmed" with the reason.
