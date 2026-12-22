---
name: e2e-scenario-repair-cycle
description: "Repairing a failing UI e2e scenario without a tap-run-ask loop: after several distinct failures, make a full static pass over the scenario logic against the UI sources and saved states before the next run; an unintended value already sitting in a field is not a fixture; fix the scenario, not the product, and never rerun an unchanged red scenario."
---

# Repair a UI e2e scenario by a static pass, not by rerun looping

## What goes wrong

A red e2e flow is repaired one visible failure at a time: one tap changed, one new run, then the next failure appears a step later. Each run is slow, each run teaches only the last step, and
the loop may never converge.

## The static pass that breaks the loop

After two or three distinct failures in one flow, stop launching runs and walk the whole scenario on paper:

1. Read the flow source and the saved evidence from the failed runs (hierarchy dumps, screenshots, state
   files).
2. For every step, write the expected screen and the reason: transitions after creating an item, dialogs
   closing, scrolling, system pickers, hide/unhide, process restart.
3. Check the whole chain, not only the last failing step - a failure at step N is often caused by state left
   wrong at step N-2.
4. Only then make the minimal scenario fix; the next run confirms the full diagnosis instead of probing for
   the next step.

## An unintended field value is not a fixture

If a saved hierarchy shows a value the scenario never typed (a field containing a number nobody entered), do
not accept it as test data. Establish from the hierarchy and the flow how the input landed in that field - a
keyboard closed over a button, a mis-targeted tap, focus left in the wrong field - and which assertions would
prove that the intended values were actually set. Hiding the keyboard fixes one step's symptom; it does not
prove the data path is right.

## Boundaries

- Fix the scenario (the flow) only. Do not weaken assertions, delete checks, or touch the product, the build
  under test, or its signing to make the flow green.
- An unchanged red scenario is never mechanically rerun "to see if it passes": a repeat without a change is a
  flaky-test rerun, not a repair. When the same failure appears twice, change the approach (more evidence, a
  different hypothesis) or escalate instead of retrying.
- A green run without saved artifacts (log, hierarchy, hashes) is not acceptance: the evidence must survive
  the run.
