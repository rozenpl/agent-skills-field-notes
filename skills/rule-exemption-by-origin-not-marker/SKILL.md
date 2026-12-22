---
name: rule-exemption-by-origin-not-marker
description: "Designing exemptions in automated checks over commits, messages or documents: an exemption keyed by a marker the checked party can write itself is bypassed by adding that one marker. Use when a lint, monitoring or compliance rule gives false positives on service entries, when adding a skip-marker to a rule, or when the rule's tests must prove that a self-applied exemption still triggers."
---

# Exempt by origin, not by a self-appliable marker

A compliance rule that scans entries (commits, messages, documents) sometimes needs exemptions for
service entries produced by automation. Keying the exemption on a text marker - a word or phrase inside
the entry - makes the rule bypassable: any author who wants the entry ignored writes that one marker, and
the rule that was meant to catch exactly this behaviour goes silent.

## Procedure

1. Classify service entries by **origin**, not content - but first prove the attribute is not forgeable.
   A subject prefix and the author or committer field are set by whoever writes the entry, so none of them
   proves origin. A verifiable source is an attribute the checked party cannot set: the
   platform-authenticated identity of the automation account, or a field the tooling itself writes after
   its own action. If no attribute passes this check, there is no exemption - every entry is checked.
2. A marker that the checked party can write itself is never an exemption. If the party writes the
   "nothing to check" marker on its own entry, the rule must still count it as a violation - otherwise the
   rule is defeated by one word.
3. Test both directions, plus the forgery case. An entry by a regular author applying the marker must fire
   the rule. An entry from the verified automation source must stay silent. And an entry with
   service-looking metadata - the tooling's subject prefix, the automation's display name - whose origin is
   not confirmed must still be counted as a violation: the test rejects unconfirmed origin even when the
   metadata looks service-grade. A test that covers only the quiet case cannot show the bypass.
4. Roll a tightened rule out in observation mode first: count the share of real violations for an agreed
   period, and only then let CI fail on it. Enabling a recalibrated rule as a blocking check on day one
   stops work on findings nobody has triaged yet.

## Release state by an authoritative field, dedup by key and window

The same rule applies to observation and monitoring logic that *releases* a hold when an entry says the
wait is over. A release keyed on a phrase inside the entry text false-triggers twice over: the phrase
already sits in the line from an earlier round, and the same event written twice within seconds looks like
two releases. Key the release on a field only the system can set (for example the ticket status), and
deduplicate events by a parsed key - subject plus event type plus a time window - instead of trusting the line text.

## How to recognise

- False positives pile up on entries written by the automation itself, and the proposed fix is "treat any
  entry containing word X as exempt".
- An observation rule fires where the same line already carries the "decision made" phrase, or two events
  with one key land within a minute, and the proposed fix is "ignore the line if it contains word X".
- A rule revision is requested without a test case for a regular author applying the exemption marker.
- A new or tightened rule is switched straight to blocking mode with no observation window.

## An approved exemption covers exactly what was approved

A suppression or exception in a check that the rule's owner has approved is one exact pair "what → with what" in
one file: add only the approved entry and no other suppressions. Extending it to similar cases is a separate decision.
Afterwards run the full regular check.
