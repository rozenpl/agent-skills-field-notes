---
name: compose-weight-internal-import
description: "In Jetpack Compose an explicit `import androidx.compose.foundation.layout.weight` resolves to the internal symbol `RowColumnParentData` and breaks compilation with a misleading error about accessing someone else's internal API. Use when a Compose build fails with \"Cannot access val RowColumnParentData.weight: it is internal in file\" while moving code that uses `weight()` inside a `Column`/`Row`. Also use when a cleanup of unused imports breaks `by remember` or `by mutableStateOf` delegates, because `getValue` and `setValue` look unused."
---

# Compose: do not import weight() inside Column/Row

## The answer first

The error "Cannot access 'val RowColumnParentData?.weight: Float': it is internal in file" when using `.weight(1f)` in Compose is not access to someone else's internal API. It is a redundant explicit `import androidx.compose.foundation.layout.weight`: the import resolves to a different symbol (`internal val RowColumnParentData?.weight`) than the scope member you want. Fix by removing the import, not by adding one.

## Why

`weight()` inside `Column { }` / `Row { }` is a member of the `ColumnScope`/`RowScope` interface and is available through the implicit receiver of the composable lambda. The top-level extension `import ...layout.weight` resolves to `RowColumnParentData?.weight`, an internal symbol in a different file, and shadows the scope member. The compiler reports it as touching an internal API even though your code never meant to.

## Steps

1. **Remove the explicit weight import.** Criterion: no `import ...layout.weight` line remains in the file. `weight()` inside the `Column`/`Row` lambda then resolves through the scope receiver.

2. **Verify by rebuilding.** Rebuild the module. Criterion: the `RowColumnParentData` error is gone and `.weight(1f)` compiles.

## Completion

- the explicit `import ...weight` is removed;
- the module compiles;
- `weight` behavior is unchanged (the modifier applies in the intended scope).

## The opposite mistake: imports that only look unused

A script or a hand-made pass that removes imports whose names do not appear in the text deletes
`androidx.compose.runtime.getValue` and `setValue`. A property delegate `var x by remember { ... }` calls them without
naming them, so the file stops compiling on the `by` line. Exclude these two names from any such cleanup, and let the
compiler or the IDE decide about imports used only by convention (operators, delegates).
