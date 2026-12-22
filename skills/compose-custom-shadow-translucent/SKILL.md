---
name: compose-custom-shadow-translucent
description: "Draw shadows and graphics-layer records in Jetpack Compose without crashes or see-through artifacts. Use when a drawBehind/GraphicsLayer.record block throws StackOverflowError in getDensity on a device, or a Modifier.shadow under a semi-transparent (glass) surface shows a light core or bleeds through."
---

# Custom shadows and layer records in Compose

## StackOverflowError from `record { }` inside a draw scope

Seen in Compose 1.7: calling `layer.record { }` (the `DrawScope.record` extension) inside `drawBehind` passes
the enclosing `LayoutNodeDrawScope` as the record's density. Any `toPx()` / `dp.toPx()` inside the record then
recurses through `CanvasDrawScope.getDensity` until `StackOverflowError`.

- JVM unit tests and Robolectric screenshots usually do not reach this path; it shows up only on a device or emulator.
- Fix: pass plain values, not the scope:
  `layer.record(Density(density, fontScale), layoutDirection, IntSize(w, h)) { ... }`.
- Check: open the screen on a real device or emulator after any change to layer recording code.

## Platform shadow under a translucent surface

`Modifier.shadow(elevation, shape)` draws the shadow under the whole shape. When the surface itself is
semi-transparent (glass), the shadow shows through, and the platform shadow has a lighter core: a band roughly one
shadow radius inside the outline looks paler than the edge.

- For translucent surfaces draw your own shadow only outside the shape: clip with
  `clipPath(shapePath, ClipOp.Difference)`, then draw the shape with a native `Paint` that has
  `setShadowLayer(radius, dx, dy, color)`.
- `setShadowLayer` on non-text drawing is hardware-accelerated from API 28; below that, fall back to a flat tonal
  surface or a software layer, and say so in the report.
- Opaque surfaces can keep `Modifier.shadow`.

## Verification

Take screenshots on light and dark themes, with and without a background image under the surface, and look at the
edge band of each card: no light ring, no shadow visible through the glass.
