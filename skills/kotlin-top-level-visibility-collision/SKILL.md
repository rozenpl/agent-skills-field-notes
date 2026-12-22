---
name: kotlin-top-level-visibility-collision
description: "Kotlin Conflicting declarations or Overload resolution ambiguity after a top-level declaration becomes internal or public; package-wide visibility and naming diagnosis."
---

# Kotlin top-level visibility collisions

A visibility change can make the compiler point at an unchanged neighboring file. Diagnose declarations sharing a package, not only lines changed in the patch.

## Inventory before editing

1. Find every declaration of the name in the affected module's relevant source sets, including generated sources if compiled by the failing task.
2. Record each file, package, declaration kind, and visibility. Distinguish the search inventory from actual conflict candidates: top-level private declarations in another file do not participate in that file's package-level lookup.
3. Compare the inventory with the visibility change. Do not assume different filenames create different namespaces: accessible top-level declarations share the package namespace.

Why: a top-level private helper is visible only in its own file. Two file-local helpers in different files can coexist. Widening a declaration to internal/public can expose a collision with another accessible internal/public declaration of the same name in the same package. A neighboring file-private declaration is not a package-wide collision candidate merely because its spelling matches. Check visibility at the actual diagnostic/use site. The compiler's reported file is where the collision was detected, not necessarily where it was introduced. Exact diagnostics depend on declaration kind and use site; not every repeated spelling is illegal.

## Choose an intentional owner

- If accessible declarations represent different concepts, give them distinct semantic names. If a helper is genuinely file-local, retain private visibility and use an unambiguous local name where needed. Do not rename an unrelated file-private helper in another file solely because the name matches.
- If they represent one shared concept, define it once under an explicit owning object and update users to reference that owner.
- If broadening visibility was unnecessary, reconsider it rather than exposing a duplicate API solely to satisfy a test.

Do not rename an arbitrary neighboring declaration without first establishing both declarations and their intended roles.

## Verify

Compile the affected module and relevant variants/source sets. Confirm both Conflicting declarations and any resulting Overload resolution ambiguity disappear. Run affected tests as required. Preserve the declaration inventory and the selected naming/ownership rationale so the fix is attributable to scope, not trial-and-error edits.
