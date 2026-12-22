---
name: android-lint-detekt-baseline
description: "Put Android Lint and detekt into an existing Android/Kotlin project as a failing check with a baseline, without silently widening suppressions or compiling the wrong variants. Use when adding lint.xml ignores, when a lint ignore with both path and regexp suppresses more than intended, when detektBaseline or detektMain tasks start compiling release or e2e variants, or when choosing detekt tasks in a mixed JVM and Android build."
---

# Android Lint and detekt with a baseline

The aim: everything that exists today goes into a baseline, any new finding fails the build, and the Security and
Correctness findings inside the baseline are triaged at once instead of being frozen there.

## Lint suppressions

- In `lint.xml`, an `<ignore>` element with both `path` and `regexp` is not "path AND message": in AGP 8.x Lint
  `path` takes precedence and the ignore covers the whole file. The suppression silently grows.
- To suppress one message, use `regexp` alone. To suppress one place, use `@SuppressLint("Id")` on the function or
  `tools:ignore="Id"` on the XML element, with a comment saying why.
- Check the semantics for the Lint version in use (lint-api sources) instead of trusting older docs.
- Prove the check works: make a temporary new finding (do not commit it) and show the check fails, then revert.

Lint `GradleDependency` fetches the Google Maven index itself (cached in
`<module>/build/intermediates/lint-cache/.../maven.google`); `gradle --offline` does not stop it. Its suppressions name
"current -> newer" version pairs, so bumping a dependency silently breaks the match and Lint fails wherever the
network is reachable. On every dependency bump update the version in those suppressions in the same commit.
When you deliberately stay below the newest version (it needs a newer AGP or compileSdk), suppress that one
dependency line with `//noinspection GradleDependency` and the reason in the same comment; the offered version may
come from the local cache rather than the current index.
Raising compileSdk/targetSdk of the project: raise helper APK modules too, or `OldTargetApi` fires on them.

## detekt in a mixed build

- The type-resolving tasks of detekt 1.23.x on Android modules (`detektBaselineMain`, `detektMain`, `...Test`)
  span several variants and may compile e2e or release variants instead of one debug variant. This is slow and can
  fail on signing or missing keys.
- For JVM modules use `detektMain`/`detektTest` (or their baseline tasks) by full path. For Android modules pick
  the variant tasks: `detektBaselineDebug`, `detektBaselineDebugUnitTest`, `detektDebug`, `detektDebugUnitTest`.
- The plain `detekt` task runs without a classpath and skips rules that need type resolution. It does not replace
  the typed check.
  For example, after a refactor that changes a function signature, `:mod:detekt` can stay green while `detektDebug`
  reports LongMethod and MaxLineLength, because the baseline entry with the old signature no longer matches.
  Before calling a change clean, run `detektDebug` (and `detektDebugUnitTest`) on every touched Android module.
- Baseline IDs differ by rule: MaxLineLength is keyed by file and line text, so moving an old long line into another
  function keeps it suppressed while a new line over the limit fails; LongMethod is keyed by signature and the
  default threshold fails at 60 lines, so a refactor that adds one line to a 59-line function trips it.
- Triage the potential-bugs, exceptions and coroutines categories from the baseline right away.
- `InjectDispatcher` fires on `Dispatchers.Default` in unit tests only under `detektDebugUnitTest`; lint and
  `detektDebug` stay green. In tests use `Executors.newFixedThreadPool(n).asCoroutineDispatcher()` and close it in
  `finally`.

## One combined check

Make one Gradle task that runs Lint, typed detekt and unit tests (for example `checks`) and document it. Other
contributors then keep it green instead of guessing which tasks count.

detekt prefers a task-suffixed baseline (`detekt-baseline-main.xml`, `-test.xml`) over the plain
`detekt-baseline.xml`: fixing an entry in the plain file can turn `detekt` green and leave `detektMain` red at the
same place. Check every baseline actually wired. Baseline IDs include the method signature: moving an old body into
a private helper surfaces its old LongMethod/Complexity findings at once; compare IDs before restructuring.
The same happens silently when a change made for other reasons (private to internal for tests, an added parameter,
a renamed composable) alters the signature: old debt resurfaces as "new" findings. Before fixing or splitting, grep
the baseline files for the function name.

The re-keying rule used in the rest of this skill: if the entry is there under the old signature and the finding is the
same one, not worse, re-key only that entry to the new signature, delete the stale one, list the old -> new pair in the
commit and have it reviewed. Do not regenerate the whole baseline. Anything beyond that is a new suppression and needs
an explicit, reviewed exception.

An Android module can carry three baselines at once (`detekt-baseline.xml`, `-debug`, `-debugUnitTest`), and the plain
`detekt` task and `detektDebug` read different ones. So after a signature edit check both tasks, not only the Android
variant: a refactor can stay green under `detektDebug` and fail on the plain `detekt` of the same module. The ID is the text of the signature, which makes the following changes count as new findings
even though nothing else changed:

- wrapping the signature over more lines;
- adding `override` when a class starts implementing a new interface;
- a class gaining a parent, since class-level keys hold the header: `TooManyFunctions:Example.kt$Example` became
  `TooManyFunctions:Example.kt$Example : ExampleParent`. It is the same finding, so the re-keying rule applies.

The same goes for a module you did not think you touched: a shared type change altered its signatures, and nobody ran
its detekt until much later. Run detekt on every module whose source changed, even by a mechanical rename.

Run the check with `--continue` when surveying: without it Gradle stops at the first failing module and hides the
rest.

## Line length check before detekt with non-ASCII text

`awk 'length > 120'` in the C locale counts bytes, so non-ASCII comments and strings give false "longer than 120".
Check added lines from `git diff` with Python (`len()` on decoded text) before running detekt.

## Moving test code into main of a new module; a branch older than main

- Code moved from `src/test` of old modules into `src/main` of a new shared test module brings along findings that
  were hidden in the old `detekt-baseline-test.xml`; they surface in `detektMain` of the new module. Fix the lines
  (`checkNotNull` instead of `!!`) rather than start a main baseline.
- A long-running branch fails the full checks on findings already fixed in main. Merge main into the branch before
  the final full run so the result reflects what will be merged.
- New code is held to the full rules even next to old baselined long lines: ReturnCount (at most 2) and
  MaxLineLength fire on the new lines only.
- Code moved from `src/main` into a brand-new module has no baseline there and fails at once on every old finding. Here a baseline is the right answer: generate it for the new module, and still fix by hand the lines
  you wrote yourself. It differs from the test-to-main case above, where the debt had been hidden on purpose.
- Splitting a screen into files to satisfy `TooManyFunctions` or `LargeClass` leaves the new files untracked. A
  `git commit` with paths or `-a` skips them, the local tree still compiles, and a build that works from the commit
  fails on a missing symbol. Check `git status` before the commit that follows a
  split.

## Baseline entries are tied to signatures

A detekt baseline entry holds the full signature of the function or class with modifiers. A new parameter, an
added `@Suppress`, or `private` changed to `internal` for a test makes the old LongMethod, CyclomaticComplexMethod,
LongParameterList and MaxLineLength findings surface as new. Do not touch the signature of an old baselined
function without need: put a separate piece of behaviour into a separate function. If the signature must change, apply
the re-keying rule above to the unchanged findings and fix those that got worse. Moving code into a new file drops it
out of the baseline too (including TooGenericExceptionCaught). `TooManyFunctions` fires when the count equals the
threshold (11 of 11).

When a baselined function needs one more parameter, group the parameters that belong together into one class.
Extracting the body into a new function only to dodge LongParameterList moves the debt and brings new LongMethod
findings.

## Which findings are yours: take a reference on a clean HEAD

A detekt baseline entry is keyed by the **text** of the line or the signature, not by the line number. When another
branch was merged in the meantime, the texts in the file drift away from the baseline and the old findings come back
as new ones. A red detekt run therefore does not prove that your change caused it.

Before you fix anything, take a reference:

1. Hide your own changes: `git stash push -- <your files>` and take your new files out of the tree.
2. Run the same detekt task on the clean HEAD and save the finding list.
3. Restore your changes, run it again, save the second list.
4. Compare the lists with the line numbers normalized away, because the same finding shifts when other lines are
   added above it: `sed -E "s/^(.*\.kt):[0-9]+:[0-9]+:/\1:/"`.

Only the difference is yours. Fix those findings honestly: wrap a long line instead of raising the threshold, replace
a magic number with a named constant (or `toUByte().toInt()` instead of a manual `and 0xFF` mask).

Do not grow the baseline and do not add a suppression to make the run green: a grown baseline and a new suppression
hide the debt instead of removing it.

Report the two counts separately - findings that were already there on the clean HEAD and findings your change
added, so a reviewer can tell them apart.

If `git status` is already clean at the start of the task, the current HEAD **is** the red-before reference: run
detekt once and keep that list. A stash of nothing adds no information.

When the missing fixes were merged into a parent feature branch rather than the base branch, a finding list
computed against the stale base contains items that are already fixed. Bring the parent branch in through the
normal merge, reconfirm the finding set on the updated base, and fix only what remains confirmed. Do not
cherry-pick into the base branch and do not edit refs by hand.

`UseOrEmpty` fires on `?: ""`, `?: emptyList()` and the same pattern for other empty collections of a nullable
receiver. Replace with `orEmpty()` (or the matching empty-preserving helper). Behaviour stays the same, signatures
do not move, so baseline ids that key on the signature do not drift.

## Classifying variant-baseline duplicates and comparing with prior analysis

When a module carries multiple baseline files (`detekt-baseline.xml`, `detekt-baseline-debug.xml`,
`detekt-baseline-debugUnitTest.xml`), the same finding can appear in more than one. Before editing any baseline:

1. List all baseline files for the module and grep each for the finding ID or file path.
2. If the same finding (same file, same signature text) appears in two or more baselines, find out which task reads each
   file. An entry in a file that no task reads can go; entries in files that are read stay. Do not regenerate all
   baselines - this hides the deduplication.
3. If an earlier change already analysed the same findings, compare against that analysis instead of classifying them
   again, and document which findings remain and why.

Do not edit `detekt-baseline.xml` blindly entry by entry. Classify first: which findings are yours, which are
pre-existing, which are duplicates across variant baselines, and which were already addressed earlier.

## Rules that surface on concurrency refactors

- Wrapping `fun f() = mutex.withLock { fUnderLock() }` creates the signature `fUnderLock`, and a `ReturnCount`
  that sat in the baseline under `f` comes back under the new name. It is the old finding: see the re-keying rule.
- `LargeClass` (default threshold 600 lines of code without comments) catches a big class growing on a fix. Count
  beforehand with a script that drops comments and blank lines, and move related logic into a helper.
- `InstanceOfCheckForException` rejects `catch (e: Exception) { if (e is CancellationException) throw e }`; use
  `catch (e: CancellationException) { throw e } catch (e: Exception) { ... }`.
- `InjectDispatcher` also fires on `Dispatchers.Unconfined` in tests: pass the dispatcher in from outside, as in
  production code.
- `LoopWithTooManyJumpStatements` counts `break` and `continue` together, and the default limit is one per loop. Filter
  the collection before the loop when the skipped items are a separate concern.

## Rules that surface on DI refactors

- A public `@Provides` in Hilt cannot return or accept an `internal` type. The compiler fails with "Function
  public exposes its internal return type". Group dependencies into one public handle (a class with `internal`
  constructor) instead of splitting the provider into several with internal types. The public provider returns the
  public handle; the internal construction stays inside the module.

## Handing a file to another app: no empty catch, no catch (Exception)

An empty `catch (e: ActivityNotFoundException) {}` around `startActivity` for send/share swallows the refusal: the user taps the button and nothing happens. A `catch (e: Exception)` hides unrelated defects in the same way.

- Make the outcome a type: success, refused (no app for the intent, or no permission), failed (file unavailable). Return it to the screen and show a localized message.
- Catch the specific exceptions (`ActivityNotFoundException`, `SecurityException`) and carry the cause in the outcome. Let everything else propagate.
- Tests: a `ContextWrapper` whose `startActivity` throws the needed exception gives the refusal cases; one that does not throw gives success; an unknown outcome must map to no message rather than to a wrong one.

## Refactoring a confirmed finding set

Extract by meaning, not to get under a counter: a helper that exists only to move lines out of a function, or a function
moved to the top level only to lower the class count, leaves the finding in place under another name. Rule by rule:

- LongMethod: extract repeatable blocks (in tests — repeated setup/assertion groups) into a local or private
  helper without changing the scenario;
- ThrowsCount: split the function by responsibility or delegate to existing checks, instead of adding a
  suppression;
- TooManyFunctions: fold duplicated validation into the private choke-point method through which every
  operation already reaches the resource, and remove the duplicate; a loop with multiple `continue` branches
  becomes `filter` + `forEach` with a throw;
- LargeClass in a test class: split the tests by topic into a sibling test class, moving whole tests without
  deleting checks — every test and every assertion must survive the move (count them before and after).

Fix only the confirmed findings, on the current base; do not hunt for new rules. After each change inspect the
diff and rerun the check. No suppressions, no baseline growth, no public-contract changes.

## produceState with an indirect assignment

Lint `ProduceStateDoesNotAssignValue` fires when `value` is assigned inside a called suspend function rather than in
the block itself (a false positive). Use `remember { mutableStateOf(...) }` plus `LaunchedEffect` instead.

## A new module with a lint baseline configured

A new Android module in a project where lint is configured with `baseline = file("lint-baseline.xml")` fails on the
very first lint run, even with zero findings: lint creates the baseline file in the build directory and aborts with
"Aborting build since new baseline file was created". The file created during the build does not land in version
control, so the next clean build fails the same way.

Fix: commit an empty `lint-baseline.xml` into the new module's source tree before the first lint run. Copy the XML
header from a neighbouring module's baseline (for example `<?xml version="1.0" encoding="UTF-8"?><issues format="6"
...></issues>`). Without the file, lint creates it in the build tree and breaks the build.

For test-only instrumented code with marker strings, prefer `@SuppressLint("SetTextI18n")` on the Activity with a
comment over growing the baseline with known debt.

## ReturnFromFinally fires on try-as-expression, not only on return in finally

In detekt 1.23.x the ReturnFromFinally rule (exceptions set, requires type resolution) has a second trigger:
the try-with-finally is used as an expression AND the finally block's type matches the try expression's type.
So `return try { X } finally { Y }`, `val r = try { X } finally { Y }; return r`, and an expression-body
`fun f() = try … finally` are all red. The sneaky case: `finally { set.remove(x) }` — remove returns Boolean,
and if the try block is Boolean too the types match and the rule fires although nobody wrote a return in
finally ("Contents of the finally block do not affect the result of the expression"). The rule is visible
only in the type-resolution variant (for example the debug detekt task); the aggregate task without types
stays silent.

The working form makes try a statement and moves the return INSIDE the try block, keeping cleanup in finally:

```kotlin
try {
    return X
} finally {
    cleanup()
}
```

Neither trigger remains, and the behaviour is equivalent: X is computed, then finally runs, then the return
or the exception propagates (including cancellation). Extracting the result into a val and returning after
does NOT work — the try stays an expression. The rule's own Spec tests confirm both branches.

Before fixing any type-resolution rule, read the rule source and its Spec at the same detekt tag instead of
guessing from the message; fix by structure, not by suppression or baseline, and verify on the
type-resolution variant, not only the aggregate one.

## Collecting all detekt findings in one run

After changes in someone else's branch, do not run the full check in a loop of "first detekt module fails — fix — rerun".
Without `--continue`, Gradle stops at the first failing module and hides the rest. One pass with `--continue`
collects everything:

```bash
gradle detekt detektDebug --continue 2>&1 | grep -E '\.kt:[0-9]' | sort -u
```

`detekt` and `detektDebug` both write to the same stdout; `sort -u` collapses duplicates. This gives a deduplicated
list of all findings across all modules. Fix them in one batch, then run the full check once. Without this approach,
each iteration costs another full run. A remaining finding only in a file outside the scope of your change is an external blocker in the report, not a silent
regression to "fix" by growing the baseline.

The aggregate task (`detekt`) and variant tasks (`detektDebug`, `detektDebugUnitTest`) find **different** sets of
findings in the same module, some of them in files the other task never touches. Excluding one task but not the other gives incompatible lists.
Always run both the aggregate and the variant tasks with `--continue` to see the full picture, and verify that a
fix closes all variant tasks of the module, not only the aggregate one.

A fast follow-up pass that runs only the analyzers on specific tasks (`gradle :m1:detekt :m2:detektDebug ...
--continue`) produces an exact "file:line:rule" list in seconds instead of another full run. Use it after the
first `--continue` pass to confirm the fix and catch anything that slipped through.

## One diagnostic Lint across all modules for a mass-finding inventory

Analogous to the mass detekt survey: when the scope of a mechanical replacement is being bounded (for example KTX
replacements after an AGP bump), do not discover the findings module by module over several rounds. Run lint
once across all modules with `--continue` and collect the full list of new findings - file and count of
places - as a single inventory for agreeing the scope.

- Fix nothing outside the agreed scope. List the out-of-scope findings once (files and counts) so the scope can be
  extended in one step.
- Only equivalent mechanical replacements inside the scope; no baseline growth, no suppressions.
- If a replacement changes behaviour (for example `commit()` where the result matters), do not suppress it:
  report the place and the observed difference.
- After the scope is settled: the full check with `--continue`, the touched module's own lint task, and the
  end-to-end scenarios on one commit.
