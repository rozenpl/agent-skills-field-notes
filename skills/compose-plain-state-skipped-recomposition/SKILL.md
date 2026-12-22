---
name: compose-plain-state-skipped-recomposition
description: "A Jetpack Compose screen that does not redraw after a tap although the state holder changed: a checkbox stays unchecked, a button stays disabled, a selection does not appear, while unit tests of the state class are green. Use when a click handler runs and the data is right but the UI is frozen, when the hierarchy dump shows checked=false or enabled=false after the tap, when a screen broke after a Kotlin upgrade, or when a state holder keeps edits in plain var or MutableList fields. Covers strong skipping on the same instance, the two fixes, a test that goes red on the wiring, and why logic tests cannot catch this."
---

# Compose skips a screen whose state lives in plain fields

## The answer first

A composable that receives the same state holder instance, whose edits go into ordinary fields, is skipped on
recomposition. Nothing tells Compose that anything changed. The handler runs, the data is correct, the screen stays
as it was.

## Why it happens

Compose re-runs a function only when something it read from snapshot state changed, or when a parent re-runs it with
different arguments. A plain `var` or `MutableList` inside a holder class is not snapshot state, so neither condition
holds after an edit.

Strong skipping mode, on by default from Kotlin 2.0.20, also compares unstable parameters by instance identity, so
a child called with the same holder object is skipped even when its parent re-runs. Before that mode an unstable
parameter forced the child to run, which could hide this design by accident. That is why such a screen can look fine
until the compiler is upgraded, or why a new screen written in the old style never works.

## Recognising it

- The click visibly arrives (a log line, a logic test), but the node does not change. The
  hierarchy dump after the tap shows the row `checked=false` and the button `enabled=false`.
- Logic tests of the holder are green: they read the fields directly and never compose anything.
- A device or emulator flow is the first thing to fail. The defect can reach the main branch with a green
  unit suite, and only a scenario on the emulator exposes it.

## Two fixes

1. **Make the edited values snapshot state**: `var x by mutableStateOf(...)`, `mutableStateListOf`, or an immutable
   state object exposed through a flow. This is the normal design and gives the narrowest recomposition.
2. **Keep the fields, add one observable revision counter** when the holder stays plain: a `mutableIntStateOf`
   incremented by every edit, read during composition by each function that shows the edited values. The read matters:
   an unread counter invalidates nothing. One helper such as `touch()` called from every mutator keeps a new mutator
   from being forgotten.

## Tests that can fail

- For fix 2: a test that every edit changes the counter. Mutation control: empty `touch()`; the test must go red and
  name the edit that did not bump it.
- A logic test does not prove the wiring. Add a Compose test that taps a row and asserts the checkbox and the button
  state on the real screen. Plain `ComposeView` under Robolectric needs an explicit recomposer to prove a transition;
  see `robolectric-test-boundaries`.
- Then run the path on an emulator. A hierarchy dump taken after the tap is the shortest proof that the fix reached
  the screen.
