---
name: compose-robolectric-window-pixels
description: "Compose captureToImage timing out under Robolectric NATIVE; window bitmap capture, boundsInWindow cropping, and ARGB conversion for bitmap generators."
---

# Compose pixels under Robolectric

Use when a Compose pixel assertion stalls at captureToImage with ComposeTimeoutException under Robolectric NATIVE graphics. This is a capture-path workaround, not proof that every timeout has this cause.

## Capture the window, then crop the node

1. Use createAndroidComposeRule<ComponentActivity>() so the test has an actual activity window. Set the content and wait for the required UI state before capture.
2. Obtain the activity's decorView. Once it has nonzero dimensions, allocate an ARGB_8888 Bitmap of that size and draw the view with decorView.draw(Canvas(bitmap)). Perform view access and drawing on the UI thread through the rule's synchronization facilities.
3. Save the full-window PNG before making assertions. Completion means a usable image was produced without stalling in the original capture path, not merely that the exception disappeared.
4. Read the target node's boundsInWindow. Translate them into the bitmap coordinate system if the decor view's origin is not the window origin. Clamp the crop to the bitmap and reject empty bounds.
5. Save the crop and inspect it beside the full window. Confirm the intended node, not a nearby region, was captured.

Why window coordinates matter: boundsInRoot is relative to the Compose root. Activity chrome or an offset content root can move that root within the window. Using root coordinates to crop a window bitmap selects the wrong pixels even though both APIs return plausible rectangles.

This workaround exercises pixels produced in a JVM graphics environment. It is not a substitute for on-device verification of hardware rendering or platform window security.

## Pass real ARGB colors to raster generators

For a bitmap generator expecting 32-bit ARGB integers, pass:

~~~kotlin
val foregroundArgb = foreground.toArgb()
val backgroundArgb = background.toArgb()
~~~

Import androidx.compose.ui.graphics.toArgb. Do not use Color.value.toInt(). Compose Color.value is a packed 64-bit representation, not the bitmap API's 32-bit ARGB value. Truncation can destroy the channels: black and white can both become zero.

## Prove the regression, not just capture success

- If the bitmap encodes data, decode it and compare the exact payload with the input. An image file existing does not prove its contents are readable.
- Run the same test against the known defective implementation: it must fail. Run it against the fix: it must pass.
- Preserve PNGs on failure. They separate an empty or misaligned capture from a generator that actually painted incorrect colors.
- Record the relevant Compose and Robolectric versions and graphics mode. A workaround observed in one configuration is not a universal API guarantee.

## Test the real dialog, not an extracted body

When the requirement is about a dialog window (for example that its explanation text is not clipped at 200% font scale), set the real dialog composable as the test content, not its extracted body in a separately sized box. A body-only test measures the box you invented, not the window the user sees; it passes or fails for reasons unrelated to the actual dialog. Assert on the window: text fully visible without overflow and both action buttons inside the window bounds.

An emulator screenshot is additional evidence, not a replacement for this test.

## Freeze a ticking countdown with the test clock

A dialog with a live countdown never settles, so idle-based synchronization and assertions race with the ticking text. Set `mainClock.autoAdvance = false` and advance time explicitly with `advanceTimeBy`, or otherwise pin time, then assert on the frozen state. Without this, tests against a counting-down window are flaky by construction.
