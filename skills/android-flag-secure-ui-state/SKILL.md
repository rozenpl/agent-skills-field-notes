---
name: android-flag-secure-ui-state
description: "Android FLAG_SECURE switching at the wrong time inside a multi-step NavHost destination; UI-state-driven capture policy and Robolectric window-flag regression tests."
---

# Drive FLAG_SECURE from the active UI step

## Why route checks fail

A single navigation destination can show several steps without changing its route, for example a cart, a payment form and an order summary. A route-only policy cannot distinguish them. It can leave capture protection enabled on an unprotected step or disabled on a sensitive one.

Use this procedure when capture policy varies within a destination. Route-based policy remains sufficient only if all states of that destination require the same protection.

## Define and wire the policy

1. List the states of the destination and the required secure flag for each. State the requirement explicitly for each step instead of inferring it from the kind of widget on screen.
2. Derive protection from the authoritative active-step state. A generic step property such as `needsSecureWindow` is clearer than matching a route string. The screen can report it through a callback to the component that owns the window policy.
3. Apply or clear WindowManager.LayoutParams.FLAG_SECURE when that state changes, even if the navigation destination stays unchanged.
4. Define ownership and lifecycle cleanup. Do not let one screen clear a flag another active policy still requires. Handle exit, cancellation, and recreation without retaining a stale decision.

Why: the window is the enforcement target, while the active UI state is the information source. Navigation identifies a destination, not every substate rendered within it.

## Regression tests

Use an actual Robolectric-managed window for JVM flag assertions:

```kotlin
val window = Robolectric.buildActivity(Activity::class.java)
    .create().get().window
```

Inspect window.attributes.flags and mask with WindowManager.LayoutParams.FLAG_SECURE. Drive production state transitions rather than setting the flag directly in the test.

Cover initial state, entry into a protected step, return to an unprotected step within the same destination, and exit/cleanup. Include the route-unchanged transition: it is the distinguishing case a route-only implementation misses.

For a failing control, temporarily mutate the policy to keep the flag always on, always off, or route-only. The relevant assertions must fail. Run the affected tests together; Gradle --continue can collect failures across tasks in one invocation instead of rebuilding separately for each test. It does not make a failing build successful. Restore the implementation and run again.

## What this proves

Robolectric verifies state-to-window-flag wiring, not Android compositor screenshot blocking. If the requirement includes actual capture prevention, verify it on a device or emulator separately. Do not substitute JVM flag assertions for device enforcement evidence.

## Screenshots of a secure screen on an emulator

With FLAG_SECURE set, `adb exec-out screencap -p` and Maestro `takeScreenshot` return a black frame (status bar only); a small PNG size (10-20 KB for a full-HD frame) is the tell. When a test report on your own app needs a real picture of a protected screen, use a test build with test data only and capture it from the emulator host through the emulator console, which reads the composed display:

```bash
mkdir -p "$OUT/emu"
adb -s "$SERIAL" emu screenrecord screenshot "$OUT/emu"   # argument: a directory; check the form for your emulator version
```

This works only on an emulator, not on a physical device, and the file is written on the machine running the emulator. Black on-device captures are also positive evidence that the flag is enforced on that screen; record which method produced each image. Look at the image before citing it.
