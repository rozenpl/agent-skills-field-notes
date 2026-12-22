---
name: kotlin-multiplatform-portable-boundary
description: "Moving Android/JVM Kotlin code into a Kotlin Multiplatform common module and proving that the boundary really holds. Use when java.io.File or another Java API compiles from commonMain, when compileKotlinMetadata or compileCommonMainKotlinMetadata is SKIPPED, when acceptance of a portable core rests on a green JVM build, when @Volatile or codePointCount fails only in metadata compilation, when commonTest fails on a JS target because of test names, when an inline function cannot be inlined into Android modules, when listing ViewModel classes to migrate, when moving UI state classes to another module breaks smart casts, or when writing a Gradle check that feature modules do not depend on implementation modules. Covers single-target source sets, forbidden-API probes, reading the executed task instead of the build result, and negative controls."
---

# A portable Kotlin core: prove the boundary, do not assume it

The promise of a common module is "nothing here depends on the JVM". A green JVM build says nothing about that
promise, and with one target Kotlin does not even try to check it.

## One target proves nothing

With `jvm()` as the only target (seen on Kotlin 2.0), `commonMain` accepts `java.io.File` and
`compileKotlinMetadata` reports SKIPPED. The build is green and the boundary does not exist: with a single target
there is no shared metadata compilation to run, and common code sees that target's API.

- Declare a second target whose API is really different, for example `js(IR) { nodejs() }`, even if nothing ships on
  it yet. With `jvm()` plus `js()`, `:core:domain:compileCommonMainKotlinMetadata` runs and fails on Java API.
- Accept the boundary only with a probe: add a call to a forbidden API (`java.io.File`) to `commonMain`, run the
  build, see the failure in the metadata task, remove the probe.
- Read which task executed, not only the overall result. `SKIPPED` or `NO-SOURCE` on the metadata task means the
  check did not happen. Keep the task line in the evidence.

## What the boundary catches

These pass the JVM build and fail in metadata compilation, or simply must stay out of `commonMain`:

| Code | What to do |
|---|---|
| `String.codePointCount` and other Java String API | write the small function in common code |
| `sortedSetOf()`, `TreeSet`, `treeMapOf`, other `java.util` collections | `filter { cond }.sorted().toSet()`: the list is sorted first, `toSet()` keeps insertion order (so iteration stays sorted) and still deduplicates; the `Set<T>` contract and set-equality tests are unchanged. Grep commonMain for `sortedSetOf\|TreeSet\|treeMapOf\|java.util`; a comment mentioning `java.util` is not an error |
| `@Volatile` without an import (the JVM resolves `kotlin.jvm.Volatile` by itself) | import `kotlin.concurrent.Volatile` |
| `ByteBuffer`, `synchronized`, `System.currentTimeMillis` | keep the implementation in a JVM module; move only an interface such as `Clock` |
| `javax.crypto.Cipher` in a signature | replace with an opaque handle type; platform code converts it at the edge |
| platform exception types in logic | a method on the interface answers the question (for example `isRetryable(e)`) |

`commonTest` with a JS target: test names must be plain Latin without spaces. Backtick sentences, normal in JVM
tests, do not compile there.

Set `jvmTarget` of the `jvm()` target to the same value as the Android modules: an inline
function from the common module otherwise cannot be inlined into their bytecode.

## Moving code without a storm

- Keep the package of a moved file, so imports in every other module stay untouched and the diff stays reviewable.
- A `typealias` left behind for a moved sealed interface or sealed class does not carry its nested types: consumers that
  wrote `Alias.Child` fail with `Unresolved reference` on every branch, even though the alias itself resolves. Import
  the source type and its nested types from the source package (`pkg.Foo`, `pkg.Foo.Child`) and keep the alias only as a
  short name for the type itself. Recognise it: after moving a type to another module behind an alias, only the
  consumers of its nested branches stop compiling.
- Modules can depend on each other's new types and then do not build alone. Move such a group in one commit and say why,
  rather than promising one commit per module.
- The moved code brings old lint and detekt debt into a module without a baseline. See
  `android-lint-detekt-baseline`, section on new modules.
- Kotlin Multiplatform modules can live next to Android, kapt and Hilt modules, but probe your combination early, before
  planning around it.

## Moving UI state classes across modules

A state class moved into another module changes smart cast rules: `if (s is ExampleState && s.item != null) { use(s.item) }`
compiled inside one module, but after the move the compiler reports `Smart cast to X is impossible, because 'prop' is a
public API property declared in different module`. The failure appears in a screen file you did not touch.

- Copy the nullable property into a local first: `val item = (s as? ExampleState)?.item; if (item != null) { use(item) }`.
  Behaviour is unchanged.
- Compile the screen module right after moving the state, and grep the screens for uses of the moved nullable
  properties beforehand; usually only one of several candidates actually breaks.

A stateful scenario in commonMain takes a `CoroutineScope` as a constructor parameter (the ViewModel passes its scope; the
contract test passes `CoroutineScope(SupervisorJob() + Dispatchers.Default)`). Queue and version logic is then testable
in commonTest without Robolectric or a Looper: poll with `repeat(600) { if (cond()) return; delay(10) }` and force races
with `CompletableDeferred` gates.

## Keep platform adapters at the boundary

When moving an Android scenario into portable code, define named scenario ports and fake implementations in
`commonTest` first; keep bitmaps and other Android-only work in an Android adapter, because a JVM-only test can
otherwise hide a platform dependency in the core. Connect feature code to the core contract rather than to a data
implementation, and prove the dependency rule with a real negative control in the graph check.

A platform port (for example a clock) can be the last constructor parameter with a common-default fake: a parallel
test branch and the existing commonTest then compile without the JVM implementation, while the ViewModel always
passes the real clock. A default of the system clock in commonMain is not allowed - the default must be a common
fake.

When an existing public API exposes a JVM type such as `java.time.LocalDate`, do not rewrite its consumers. Put the
algorithm on small common value types, leave a thin adapter with the old package and signatures, and convert only at
that edge. Replace `String.format` and `java.util.UUID` with common Kotlin implementations. Run
`compileCommonMainKotlinMetadata` and require it to be executed, not `SKIPPED`, before accepting the move.

## Inventory the classes by inheritance

A list of what must migrate, built by searching the suffix `ViewModel`, misses real descendants with other names,
including state holders and lifecycle owners. Search by inheritance and account separately for what you excluded;
state "no business logic" explicitly rather than by omission.

A regex for inheritance needs its own control. A pattern taking the first word after the colon silently misses a
parent written with its full package name and a class that descends through an intermediate class, and a table check
stays green. Put both shapes in a fixture: a class with the fully qualified parent and a child of a descendant. A
control beside the real tree also tells a recognition bug apart from a part of the tree that was not walked at all.

## A dependency-graph check needs a real negative control

A Gradle task that fails when `feature/*` depends on an implementation module proves itself only by failing:

1. Insert the forbidden dependency into a real build file at a line that really exists. If a module takes the
   dependency through `api`, a `sed` pattern for `implementation` matches nothing, and the "control" runs on an
   unchanged file.
2. Confirm that the insertion appears in `git diff` before running.
3. See exit code 1 and the offending edge named in the message, for example `:feature:x -> :data:y`.
4. Remove the insertion and see green again.

Connect the task to the main check only after every module has been converted, and record what is still not proven:
an interface implementation compiled but never run on a device is compiled, not tested.

## On a JS target, prove that the filter selected the expected tests

With some Gradle and Kotlin versions `--tests "*.SomeContractTest"` on `jsNodeTest` can finish `BUILD SUCCESSFUL`
without XML, while a full-package filter (`--tests "some.pkg.feature.*"`) selects the tests.

- Confirm execution by fresh `build/test-results/jsNodeTest/TEST-*.xml`: non-zero `tests` minus `skipped` in the named
  classes, not by the task status. `UP-TO-DATE`, `FROM-CACHE` and a green build are not execution.
- Treat the full-package filter as a candidate, not a universal rule. A filter that matches nothing can exit green.

## Proving format compatibility from pure sources without adding Android to the build

Example: an order catalog is exported to a file by pure Kotlin code, and a separate JVM report tool parses that file.
The question is the exporter's output, not a round trip through one implementation.

- Add the concrete files to `compileTestKotlin.source(rootProject.file(...))` and substitute the JVM input-output
  adapter: the pure files enter **only** the test compilation, and the app module stays free of Android.
- Compare the output of both sides on the same fixed input; a difference in one field is the finding.
- Be explicit about the boundary of the proof: this shows algorithm and format compatibility, not the behaviour of a
  device.

## Parity test: portable scenario vs platform wrapper

When logic has already moved into the portable core and a thin platform wrapper remains, prove that the two behave the
same.

- Add a parity test: the common portable scenario and the thin platform wrapper are built on the same synthetic
  record of the real storage, and their states are compared. This catches a wrapper diverging from the scenario,
  not just freezes current behaviour.
- Use two disposable copies of the tree for parity and its negative control. Mutate the wrapper
  only in the negative copy; show the same test fails on the changed behaviour there. The reviewed tree is
  not edited.
