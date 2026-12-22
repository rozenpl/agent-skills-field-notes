---
name: stale-repo-documentation
description: "Verify reported defects against current code, tests, ADRs and other recorded decisions before planning fixes. Use for inherited reviews, stale issue lists, non-reproducing bugs, or failures that may be accepted behavior. Distinguishes documentation drift, already implemented decisions, and unauthorized policy reversals."
---

# Documents in a repository are dated evidence, not current state

A repository makes two kinds of statement about itself.

**Executable claims** are the code and its tests. They are current by construction: running them tells you what is true today, because there is no gap between the artefact and the assertion.

**Narrative claims** are the README, the review report, `TODO`, `CHANGELOG`, docstrings, architecture notes and the issue tracker. Each was true when written. Nothing forces any of them to age with the code.

The whole failure mode follows from one asymmetry: **a fix invalidates the document that requested it, and has no reason to touch that document.** The commit that repairs the bug closes the loop in code. Updating the review report is separate, optional, unrewarded labour. The better the team, the more reliably the fix lands and the paperwork does not, because the fix was the point.

So the defect list you found is systematically biased toward describing a *past* state, and the bias grows with the project's health. A well-maintained repository is exactly where an old review report is most likely to be entirely obsolete.

## The pull toward narrative

Narrative claims are cheap to consume and expensive to check. A review report hands over twelve defects in the time it takes to read a page; reproducing one of them costs twenty minutes and a working environment.

Under any time pressure this gradient wins. The result reads like diligence, being specific, structured and quantified, while resting on nothing observed. An assessment assembled this way is not a weak assessment; it is a **report about a document**, presented as a report about a system.

Name that distinction out loud in your own output. It is the difference between an error caught in ten minutes and one that becomes the foundation of a work plan.

## Three claim types, three decay rates

Not everything in an inherited document rots at the same speed, and treating the whole file as uniformly suspect wastes effort.

| Claim | How to verify | Cost | Decay |
|---|---|---|---|
| it runs, producing this output | run it | low | none: you just observed it |
| feature X is absent | search the whole tree for X | low, and **exhaustive** | slow, and visible when wrong |
| defect Y exists | reproduce Y | high, per item | **fast and silent** |

The middle row is the useful surprise. Absence is checkable exhaustively and cheaply, because a search covers every file and zero hits is a real result. A vendor that is genuinely unsupported yields no matches anywhere: not in code, not in fixtures, not in tests, not in docs.

```bash
# an absence claim, settled in one command
grep -rhoiE 'vendor_a|vendor_b|vendor_c' --include='*.py' --include='*.yml' . \
  | tr 'A-Z' 'a-z' | sort | uniq -c | sort -rn
```

Presence-of-defect claims have no such move. Each is its own experiment, and a failure to reproduce is not evidence either way.

Practical consequence: **when relaying an inherited assessment, the section on what is missing is far more trustworthy than the section on what is broken**, and you should say so rather than presenting both with equal confidence.

## The check that costs one command

Every dated document is bounded by its date. Ask what landed after it.

```bash
# what the document could not have known
git log --oneline --after=<doc-date> --grep='fix\|review\|bug' -i
```

A commit titled along the lines of *fixes from code review* sitting immediately after a review report is not a hint; it is the answer. Read that commit's diff before repeating a single line of the report.

If the document carries no date, derive one:

```bash
git log -1 --format=%ai -- REVIEW.md              # when it was last touched
git log --oneline --after=<that date> | wc -l     # commits it does not cover
```

Forty commits since the document is not automatically forty commits of contradiction, but it is the number that belongs in your report beside any claim taken from it.

## Fixes leave fossils, and they are cheaper to find than bugs

Reproducing a defect is expensive. Finding the **scar of its repair** usually is not, because a good fix is named after the problem it solves.

Look for a guard function, a validation branch, or a test whose name matches the defect:

```bash
# claim: a string reading false is treated as truthy
grep -rn '_as_bool\|to_bool\|parse_bool\|strtobool' --include='*.py' .

# claim: duplicate identifiers collapse silently
grep -rn 'seen\|already defined\|duplicate' --include='*.py' .

# claim: empty input raises an unhandled error
grep -rn 'raise .*Error' --include='*.py' . | head
```

A hit is strong evidence the defect was addressed. A comment inside such a function explaining the exact trap is close to conclusive: **nobody writes a comment about a trap they have not met.** Prose in the code narrating a footgun is a fossil of the very report you are holding, seen from the other side of the fix.

This inverts the usual cost ordering. Instead of reproducing twelve defects, search for twelve scars, then reproduce only the ones with no scar.

## Falsify one before relaying twelve

A defect list is a set of falsifiable predictions, and they are correlated: they came from one pass by one reviewer at one commit. That correlation is what makes sampling work.

Pick the cheapest claim on the list and test it. If it does not reproduce, the list is not mostly right with one stale item. It is a snapshot from before a repair pass, and every entry must be re-derived rather than spot-patched. One thirty-second check redirects the entire assessment.

Prefer the claim cheapest to falsify, not the one that matters most. You are testing the document, not the system.

## Issue trackers and CHANGELOGs decay differently

Do not apply one rule to every narrative artefact.

**Open issues are not present defects.** An open issue is an unclosed ticket. Closing tickets is manual, unrewarded and routinely skipped, so open issues accumulate items fixed long ago. Treat the tracker as a queue of claims weighted by last activity, never as an inventory of current faults.

**CHANGELOGs go incomplete rather than wrong.** Being append-only, entries stay true; the failure is omission. A CHANGELOG is therefore decent evidence for what it says and weak evidence against what it omits.

**READMEs overstate.** They are written at moments of optimism, describe intent alongside behaviour, and are updated when features are added but not when features are removed or break. Aspirational statements outnumber stale ones.

**Docstrings and inline comments are the most reliable narrative**, because they sit in the file being edited and are seen by whoever changes the code. Not reliable, merely the best of a poor category.

## Report what you ran separately from what you read

This is the part that decides whether an inherited error is a ten-minute correction or a week of work built on sand.

Structure any assessment so the provenance of each claim is visible without asking:

- what you executed, with observable evidence: file sizes, exit codes, counts, output excerpts
- what you established by reading the code
- what you took from a document, **naming the document and its date**, marked explicitly as unreproduced

The last line carries the weight. A sentence of the form *I did not reproduce these myself; they come from `<document>`* costs nothing to write and converts a silent, load-bearing error into a flagged, cheap one. It is also the claim a reviewer checks first, which is exactly what you want.

An assessment without that separation is unusable even when it happens to be correct, because nobody downstream can tell which parts to re-verify.

## Before fixing a reported defect: accepted behavior versus a bug

A fresh defect report can be wrong even when it accurately describes current behavior.
It may judge a branch in isolation without consulting the decision that requires it.
Staleness is therefore not the only reason to reject a proposed fix.

1. Extract the claimed failure, expected behavior, and proposed acceptance criterion.
   Compare them with the architecture decision records (ADR), the threat model
   and existing tests. A policy that deliberately clears sensitive state
   despite an accepted availability risk can produce a failure without violating the design.
2. Read the current implementation before applying a decision. It may already
   implement the decision while a document still describes it incorrectly. Identify the
   mismatch as documentation, implementation, tests, or an unresolved policy conflict.
3. If the behavior follows an accepted decision, do not silently reverse it as a bug fix.
   Present the trade-off to the maintainers: keep the accepted behavior or make
   a new decision with its security and availability consequences.
4. Do not change ADRs, threat-model rules or design-system requirements as a side effect of
   a fix. Flag the conflict rather than relaxing the criterion to make a test pass.

A useful pre-fix record contains: reported symptom, governing requirement with file and
line, current behavior and test evidence, classification, and the decision needed. This
prevents a technically successful patch from becoming an unauthorized policy change.

A repair fossil is not proof: a guard or matching test suggests a fix, but checking its
relevant execution path establishes that the reported case is covered. Text search can
establish absence only within its declared files and recognition rules; use a positive
control and inspect alternative implementations before calling a feature absent.

## What good looks like

For an unfamiliar repository you have been asked to evaluate:

1. Run it. Generation, build, tests, whatever the entry point is. Record concrete outputs, not a verdict that it worked.
2. Settle absence claims by exhaustive search: they are cheap, and they are the part a plan actually depends on.
3. Date every narrative document, and list the commits that postdate it.
4. Search for fossils of the fixes before reproducing the defects.
5. Falsify one defect claim. Let the result decide whether the list is usable at all.
6. Report provenance per claim, and never let a document's assertion enter your summary wearing the same voice as your own observation.

Step 6 is not politeness. It is what makes steps 1 through 5 recoverable when one of them was wrong.
