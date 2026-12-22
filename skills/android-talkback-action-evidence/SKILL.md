---
name: android-talkback-action-evidence
description: "Android TalkBack e2e evidence when coordinate taps skip a sheet or are mistaken for accessibility activation, when a criterion requires that TalkBack itself performed the action, or when a sheet item disappears from the tree at large font scale; verify AccessibilityNodeInfo focus, one ACTION_CLICK, Compose node ownership, an observing probe with a neutral-point gesture and a TalkBack-off control, and the boundary between platform accessibility and actual screen-reader interaction."
---

# Prove accessibility activation, not coordinate input

## Why a successful tap is insufficient

A coordinate input event does not identify the accessibility node or establish that TalkBack
activated it. With TalkBack enabled, gesture interpretation can depend on focus and exploration
state. Two injected taps near a floating action button can produce a transition followed by
an unintended action on the newly opened sheet. A passing end screen can hide a skipped step.
Neither coordinate placement nor a successful final assertion proves the claimed activation path.

## Instrumented evidence chain

Use Android instrumentation with UiAutomation and AccessibilityNodeInfo when the criterion
requires accessibility focus and node activation. Verify signatures against the installed SDK;
the steps below are an API sequence, not a complete portable test harness.

1. Confirm the intended screen, device settings, and enabled accessibility service. Record
   font scaling when testing enlarged text. Find the target by accessible name or content
   description and expected role, not by fixed coordinates. Disambiguate repeated names.
2. Inspect the live accessibility hierarchy. In Compose, a child's label and a parent's
   click action can reflect mergeDescendants. Resolve the actionable semantic owner instead
   of declaring a defect solely because a text dump separates the label and action.
3. Request ACTION_ACCESSIBILITY_FOCUS on the resolved node. Wait for the change, refresh
   or reacquire the node, and assert isAccessibilityFocused. A successful request return
   value alone does not prove the focus state. UI changes can invalidate node handles.
4. Perform exactly one ACTION_CLICK on the intended actionable node. Assert the expected
   sheet or destination node appears before issuing any further interaction. Record both
   intermediate and final states so an accidental second action cannot masquerade as success.
5. If enlarged content is off-screen or absent from the exposed tree, scroll and reacquire
   by semantic identity. Do not replace a missing semantic target with a coordinate guess.

A uiautomator dump is useful for hierarchy context, but does not establish accessibility
focus. Assert focus through AccessibilityNodeInfo rather than treating input focus or a
selected attribute as accessibility focus.

## Platform action is not proof of TalkBack authorship

UiAutomation directly requesting focus and click establishes an Android accessibility-action
path. It does not, by itself, establish that TalkBack processed a user's gesture or performed
the action. For a criterion specifically requiring the screen reader, add evidence of the
actual TalkBack interaction and resulting focus/activation, through an observable service
path or a recorded manual test. State which claim the automation really establishes.

Use an independent negative control matched to the criterion. If the harness claims its
interaction requires TalkBack, repeat with TalkBack disabled and confirm that the claimed
service-dependent path is absent. A direct ACTION_CLICK may work without TalkBack; that
outcome is not necessarily an application defect, but it invalidates the claim that this
click proves TalkBack participation. Do not force a failing control by changing the UI or
asserting unrelated state. An invalid node or missing action is a separate harness control,
not a substitute for proving service involvement.

### Making TalkBack itself perform the action (not verified end to end)

Once the API path (focus, one ACTION_CLICK) is proven, repeating it or adding more injected taps
proves nothing new about TalkBack. Change the experiment instead:

1. First confirm that input reaches touch exploration at all: with TalkBack on, one tap over the
   target must move accessibility focus to it and must not activate it. If one tap opens the sheet,
   the injected input bypasses TalkBack, and every later "TalkBack" result from that harness is
   really a coordinate tap.
2. The probe only observes: it reads focus and node state and never calls performAction. With focus
   on the target, issue the TalkBack activation gesture - a double tap at a neutral point away from
   the target, or the TalkBack keyboard activation shortcut where the device has a keyboard. A
   double tap on the target itself can be read as two coordinate taps.
3. Negative control: the same gesture with TalkBack off must not open the sheet. If it does, the
   gesture is not service-dependent and does not prove TalkBack authorship.

Why: the probe that clicks is the author of the click. Only an observing probe plus a gesture that
means nothing without the service shows that TalkBack performed the action. This sequence has
not been executed end to end on a device; treat it as the next experiment, not as a proven recipe.

### A sheet item missing at large font scale

A modal bottom sheet with a scrolling column can push its last item past the scroll edge at 200%
font scale. Compose does not expose nodes that are scrolled out of the viewport, so the item is
absent from the tree, not inaccessible. Scroll to the end and reacquire the node before calling it
missing. If the same text also exists on another screen, a search by text can land on that one -
check which screen owns the found node.

## Adjacent transition evidence: a protected screen and Recents

For a criterion about what Recents shows of a protected screen, sending a key event is not proof of
which screen was shown. Capture current window focus, the relevant SECURE flag, and a known
screen-identifying accessibility node before and after the transition. Send keyevent 187
once from the intended screen, without a preliminary BACK that changes the starting state.
Window flags establish window state; they do not alone prove the rendered Recents thumbnail
is protected. Inspect the rendered result when thumbnail behavior is part of acceptance.

## Done when

- Node identity, actual accessibility focus, one activation, and the intermediate destination
  are evidenced in order.
- Compose label/action ownership and scaled off-screen content were handled semantically.
- The report separates platform accessibility coverage from actual TalkBack interaction.
- Negative controls test the stated claim, rather than manufacturing a failure.
- For a "TalkBack performed it" claim: one tap was shown to focus, not activate; the probe only
  observed; the neutral-point gesture did nothing with TalkBack off.
- If instrumentation cannot run, report that boundary; never relabel taps as focus evidence.

## Driving TalkBack gestures on an emulator

- `adb shell input swipe` and `input tap` do not reach touch exploration while TalkBack is on: the focus does not
  move. One-finger gestures work only as kernel touch events (`sendevent` to `/dev/input/eventN`, coordinates in
  the device range, often 0..32767, not pixels).
- A uiautomator dump taken during traversal resets accessibility focus to the top of the screen. Take one dump
  before the traversal and locate the focused node on each step from the green focus frame in a screenshot.
- A fast swipe on a long list flings past items; scroll with a slow swipe (300 ms or more).

## Screen state can reset when TalkBack starts

Enabling TalkBack is an accessibility change, and a screen may react to it by resetting temporary state such as an
expanded or revealed value. Enable the service first, then bring the screen into the needed state. TalkBack on an
emulator may accept neither a double tap from kernel events nor Alt+Enter; if the speech cannot be captured, prove from
the dump that the value and its label are separate nodes and say that the speech itself was not captured.
