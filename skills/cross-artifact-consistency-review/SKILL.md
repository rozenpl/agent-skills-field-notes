---
name: cross-artifact-consistency-review
description: Accept work that spans several files by checking the joints between them, not each file alone. For whoever frames the review (claims handed to a reviewer must include cross-file claims) and for the reviewer (a promised-versus-present table, in both directions). Use when accepting a stage or task where user journeys and mockups, ADRs and code, README and configuration, a runbook and its scripts, or a plan and the delivered work must agree - and whenever a review passed "file by file" while nobody compared the whole.
---

# Reviewing the joints between artifacts

Multi-file work rarely breaks inside a file. It breaks between files. The user journey promises an export button and the mockup never draws it. The ADR picks one storage mechanism and the code writes to another. The README says port 8080 and the configuration says 8443. Each file on its own reads cleanly, and a file-by-file review honestly accepts it.

## Why it gets missed

A reviewer confirms exactly the claims it is given. If the request reads "the journeys file is complete, the mockup has all its screens, the ADRs are present", every claim is true and the review passes while the journeys and the mockup disagree. The miss is in how the review was framed, not in the reviewer.

This matters most with independent reviewers such as a second person or an assistant with fresh context: they have no memory of what was intended, so they check only what the request states.

## If you frame the review

Put the **joints** into the claims, not just the contents:

- "the checkout journey can be completed in the mockup in 3 taps, as the journey states";
- "every screen named in the journeys exists in the mockup and renders";
- "the export format in the code matches the ADR: batch size, the listed exceptions";
- "ports and addresses in the README match the configuration and the deployment guide".

Hand over every file on both sides of each joint. Without the other side, the reviewer has nothing to compare against.

## If you review

1. **List the source's promises.** From the source document (journey, ADR, README, plan) extract checkable promises: numbers, screen and field names, formats, ports, steps. Each with a line number.
2. **Find each one on the other side.** In the mockup, code, configuration or scripts: is it there, does it match. Recount numbers yourself (taps by the counting rules the source defines) instead of copying them from the text.
3. **Go the other way too.** Anything present in the implementation but promised nowhere is also a finding: either a forgotten decision or unrequested scope.
4. **Report as a table:** promise - where (file:line) - other side (file:line or "absent") - match. Accept only when there are no mismatches or each one is explained.

Before concluding "absent from the mockup" or "0 matches", run the instrument against something known to be present - see `verification-false-negatives`.

## A derived table is checked against its generator

A table, index or list produced from a source is edited through that source, never patched by hand - and the review
compares the committed artifact with the output of its generator.

A generator taken from a branch you do not trust is executable code: read the script and its dependencies and run it
in isolation, or compare statically (the generator's logic against the committed artifact) and say that no run was
performed.

- Fix the generator's input or template, then run the generator and require exit 0.
- Compare the committed artifact with the fresh output: they must be identical. Any difference means the artifact
  was patched by hand.
- One changed row among unchanged neighbours is the fingerprint of a manual patch: a regenerated table changes the
  whole block or keeps the same shape of ordering.
- Report the generator command, its exit code and the diff scope, not the new content alone.

## Machine comparison of two lists: only rows are facts

When a script compares a table in a document with its source list, compare table rows, not the whole text of the file. The same identifier also appears in a section heading and in a change history, and the comparison then reports dozens of false mismatches on a correct document.

- Select only table rows: they start with `|` and contain the key; the columns are known in advance.
- Count and print separately: table rows, history rows, matches outside the table. A false hit then stays visible.
- Positive control before the verdict: change one cell in a separate copy of the file and make sure the comparison
  finds exactly that cell. Otherwise the check cannot tell "everything matched" from "nothing was read".
- False mismatches are a reason to fix the comparison, not the document.
