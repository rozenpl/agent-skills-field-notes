---
name: kapt-metadata-provenance
description: "Diagnose kapt \"Provided Metadata instance has version ...\" errors by separating the metadata author, the processor's reader and the compiler into three independent checks. Use when the class at the top of the validation trace may only carry the annotation rather than author the incompatible metadata, when judging Kotlin metadata compatibility after a Kotlin or dependency bump, or when a fix needs a before/after control without skip-metadata-check flags."
---

# Who wrote the incompatible Kotlin metadata

The kapt error "Provided Metadata instance has version X, but supported version is Y" names the class it
failed on. That class can be only the carrier of the annotation, not the author of the incompatible
metadata: the processor met it while reading something else. Diagnose the provenance before changing
versions or relaxing checks.

## Find the real wrapper

Walk down the validation trace to the cause that actually wraps the processing environment - for example
the methods of a class that holds `@Metadata`. The class at the top of the trace is where reading failed,
not necessarily where the bad bytes were produced.

## Three independent checks

Keep three questions apart and answer each with its own evidence:

1. **Who wrote the metadata.** Compare the `mv` (metadata version) of your own kapt stub, the `mv` of the
   class from the allowed JAR (`javap -v` on the class file), and the versions of the `*.kotlin_module`
   files inside the JAR/AAR. Mixed versions inside one artifact are possible and decisive.
2. **What the reader can read.** The maximum metadata version the annotation processor supports. A bump of
   the writer beyond it breaks kapt even when everything else is consistent.
3. **Whether the compiler is compatible.** `compileDebugKotlin` is an independent outcome: a fix that makes
   kapt green does not prove the compiler accepts the same metadata.

Use `dependencyInsight` on the compile classpath to see where the metadata-bearing dependency enters and
which version wins the resolution.

## Control the fix on a trial tree

Fix and verify on a separate trial tree, not on the tree you ship from, and record the before/after state of all
three checks. Never get to green with a flag that skips the metadata check: it hides the incompatibility
from the next reader instead of resolving it, and the failure returns on the next unrelated bump.
