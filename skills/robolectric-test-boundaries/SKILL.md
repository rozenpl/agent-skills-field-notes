---
name: robolectric-test-boundaries
description: "Robolectric tests involving viewModelScope, Main.immediate, unavailable AndroidKeyStore, or WorkManager/Room native SQLite failures that occur only in the full module; choosing tests without false green results. Also: tests that suddenly see English strings after a values-en folder was added, text overflow assertions that are wrong because Robolectric measures text with a stub, SharedFlow events lost before collection, ViewModels refusing work because availMem is 0, Application startup crashes involving Hilt or AndroidKeyStore diagnosed from the actual stack and Application class, and a test AndroidKeyStore provider. Includes SAF content:// stream registration and explicit environment branch controls."
---

# Robolectric boundaries that can produce false confidence

Distinguish a harness limitation from the Android behavior under test. A missing provider in a JVM test does not prove correct handling of a device-side provider failure.

## Synchronous ViewModel branches

For a synchronous action using `viewModelScope`, first try the existing `RobolectricTestRunner` and inspect `state.value` after the action. `Main.immediate` can resolve through the Android Looper without `kotlinx-coroutines-test`.

This is not a general coroutine scheduling guarantee. The test must exercise the intended branch and assert its state change, not merely construct the ViewModel. Delayed or suspended work needs explicit scheduling control; immediate state reads alone do not cover it.

With `Dispatchers.Main.immediate`, `launch` in `viewModelScope` from the Robolectric main thread runs **synchronously** inside the ViewModel method when the fake has no real suspend point. An assertion of the form `phase as BusyState` then throws `ClassCastException` because the phase has already moved on. Assert the state that remains after the method returns, or put a genuine suspend point in the fake if the in-flight phase is the thing under test. `Shadows.shadowOf(Looper.getMainLooper()).idle()` is for queued `Dispatchers.Main` work; it is not required for `Main.immediate` that already ran.

### "Edit during save" exists only behind a real suspension point

With `Main.immediate` the body of `launch` called from the main thread runs synchronously up to its first genuine suspension (an await or suspend call into the store). Look for a "state changed while saving" window only after that point:

1. A scenario that refuses synchronously (validation before any store call) has no gap between the state snapshot and the result being written. A test that edits the state after `save()` and waits for the refusal to show up hangs or lies: the edit itself clears the problems the refusal had set. Check such a refusal as a final state instead: the edits are intact, the saving flag is off, the problems are shown, and a repeat after the correction succeeds.
2. The only branch where an in-flight edit is real is the asynchronous one, with the fake store behind a `CompletableDeferred` gate that the test opens on purpose. Keep the test that the result is merged into the current state (not written over the snapshot) in that branch.
3. A mutation control for the merge turns red exactly on that test when the mutant changes where the state is written (`update { merge }` replaced by `value = result`). The neighbouring tests, such as repeat protection, must stay green under the same mutant; if they go red, the control is not isolated.

## SharedFlow events lost before collection

A `SharedFlow` without replay drops an event emitted before the collector is actually subscribed. After `launch { flow.collect { ... } }` call `shadowOf(Looper.getMainLooper()).idle()` before triggering the emit; otherwise the test sees no event and the failure looks like a product bug.

`MutableSharedFlow` with `replay = 0` is sharper: `emit` with zero subscribers does **not** suspend, it drops the value. If the ViewModel emits on `Main.immediate` inside the method under test, a collector started on ordinary `Dispatchers.Main` plus `idle()` subscribes too late. Subscribe on the same dispatcher the VM uses:

```kotlin
CoroutineScope(Dispatchers.Main.immediate).launch {
    vm.events.collect { seen += it }
}
```

before calling the method. `idle()` still belongs to queued `Main`, not to `Main.immediate`.

## AndroidKeyStore is not a generic Cipher

When `NoSuchProviderException` occurs for `AndroidKeyStore`:

1. Separate the provider operation from the pure decision made from its outcome.
2. Exercise distinct success, error, and cancellation outcomes in JVM tests.
3. Keep provider wiring and device-backed behavior explicitly unverified until an Android device or emulator test covers them.

A usable `javax.crypto.Cipher` proves only that the JVM has that cipher implementation. It does not verify AndroidKeyStore key creation, access, or provider integration. A synthetic failure tests application decision logic, not the actual device failure mechanism.

### Diagnose startup before choosing a substitution

Read the complete exception chain and identify the actual Application selected by @Config and the manifest. Trace which startup call requests AndroidKeyStore. Do not assign the failure to Hilt merely because Hilt is used elsewhere in the application. If the test already uses plain android.app.Application, replacing it with the same class removes nothing and cannot address the cause.

A claim that a Hilt Application fails on AndroidKeyStore under Robolectric needs an isolated reproducer, its stack trace, and the selected Application class. Bound the claim to that configuration and version. To attribute the difference to the test environment rather than shared application code, also show the corresponding operation working on an Android device or emulator. Without that comparison, report a reproduced JVM startup failure, not a general platform limitation.

Inspect the actual dependency constructor or factory before inserting a key substitute. Name the parameter or interface that owns the unwrapped key; do not assume it is the last constructor argument. Use explicitly disposable test bytes and Room in memory. Never feed a production key into the test or commit real key material. This preserves repository logic while removing only the unsupported dependency.

Three ways around the missing provider, chosen from the diagnosed call path:

- **Bypass the key store.** If the class under test takes an already unwrapped key as a dependency, pass a disposable test key; Room in memory then works with real encryption code and no keystore.
- **Replace the Application only when startup is the cause.** If the stack shows the real Application touching the keystore during startup and the test does not need injection, `@Config(sdk = [34], application = android.app.Application::class)` can bypass that startup path. It also removes Hilt Application initialization from coverage. It does not prove Hilt wiring works, and it cannot fix a keystore call made later by the repository itself.
- **Install a test provider named `AndroidKeyStore`.** Register a `java.security.Provider` subclass (the `android.jar` constructor takes a `double` version, `Provider(NAME, 1.0, info)`), and `putService` entries for `KeyStore` and the `KeyGenerator` algorithms the code uses (for example AES and HmacSHA256) whose `newInstance` returns JVM implementations; take the alias from `KeyGenParameterSpec.keystoreAlias`. Pass the same `KeyStore` instance to every manager. Install it in `@BeforeClass` when the Application itself needs it. This lets the real Activity run, but it is still a JVM provider: hardware-backed behavior stays unverified.

## Locale changes when a values-en folder appears

Robolectric's default locale is en-US. While a module has only default resources in another language, tests read those strings. The moment `values-en` is added to the module, every test without a qualifier switches to English and literal assertions fail. Annotate tests that assert non-English text with `@Config(qualifiers = "de")` (or the language you assert), and for bilingual checks use two classes with different qualifiers that also assert `resources.configuration.locales[0]`. A partial `values-en` falls back per string, so some strings stay in the default language under English - check before calling it a bug. A qualifier string without a language (`w411dp-...`) also means English: prefix it with `de-`. Strings that are data rather than labels (a key, a file name) must stay identical in every language, or lookups by that name fail - find their use in code before translating.

## Text measurement is a stub

Under the default `GraphicsMode.LEGACY` Robolectric measures text with a placeholder, whatever the font size, so a
wrapping or line-count test proves nothing there. Assert what the code controls - `maxLines`, `overflow != Ellipsis`,
bounds. Measure line breaks only under `@GraphicsMode(GraphicsMode.Mode.NATIVE)`, still with a mutation control, and
leave final visual wrapping to a device or emulator check. Do not use `didOverflowWidth` as the verdict in either mode:
check `isLineEllipsized` and the line bounds instead. A `DropdownMenu` popup does not move with its anchor under
Robolectric, so popup placement belongs to a device check.

## Prove "takes at most X % of the screen" by measured share

To fix a layout defect such as a banner occupying a third of the screen at 200 % font, measure the share instead of judging by eye:

1. Put `Modifier.testTag(...)` on the element's container (harmless in production).
2. Annotate the test `@GraphicsMode(GraphicsMode.Mode.NATIVE)`. In LEGACY text has a stub width, the element is about 18 px high and the check passes vacuously.
3. Compare `boundsInRoot` of the tagged node with `boundsInRoot` of `composeRule.onRoot()` and assert the share in the test (`node.height <= root.height * 0.25f`). The threshold lives in the test, so the fix is a number that can be checked.
4. For line breaks read `TextLayoutResult.lineCount` through `SemanticsActions.GetTextLayoutResult`; it is real under NATIVE only.
5. Red-before: revert only the behaviour (not the tag, not the test) and run the same tests; they must fail with the measured numbers in the message.

A string without spaces (a long identifier) is broken inside the word when it does not fit. "Do not split mid-word" is therefore fixed by giving the text width, not by a wrap setting.

## Environment values that default to zero

`ActivityManager.MemoryInfo.availMem` is 0 under Robolectric. Code that checks free memory before loading a file refuses, and the test only reports "preview never arrived". Set it with `shadowOf(activityManager).setMemoryInfo(...)` (for example 2 GB). For `getString` inside ViewModels in `:app` tests enable `unitTests.isIncludeAndroidResources = true`.

## SAF input needs a registered stream

A synthetic `content://` URI does not by itself provide readable bytes to the test ContentResolver. Register the input with `shadowOf(contentResolver).registerInputStream(uri, stream)` before invoking the reader. Use a neutral fixture URI such as `content://example.provider/input` and assert the actual bytes or parsed result, not merely that the picker callback fired.

This supplies test data through the shadow; it does not validate a real document provider, URI permission grants, or persisted access on a device. Use separate success and failure fixtures when those decisions are under test.

## Prove the branch selected by the environment

Set free memory deliberately above and below the application's threshold and assert each resulting branch. A default zero can accidentally cover only rejection while a test appears to cover loading. Likewise, enabling Android resources is setup; assert that the relevant string is actually read under the intended locale.

For locale-dependent tests, assert the selected locale as well as the text. For URI-dependent tests, assert returned data. Record the environment values that caused each branch so a green test is not mistaken for coverage of a path it never reached.

## WorkManager/Room passes alone but fails in the suite

If a selected test passes with `--tests` but the full module fails with native SQLite `UnsatisfiedLinkError` when SDK levels vary across classes, try `@SQLiteMode(LEGACY)` on the affected class.

Acceptance requires rerunning the full module. A selected class cannot reproduce cross-class SDK/native-library interaction. This addresses a Robolectric harness problem; it is not evidence that production SQLite behavior has changed or been verified.

A native crash with exit code 134 in one module while several modules run in parallel can be a flake. Rerun that module alone, record the rerun and its result; do not hide it.

## runBlocking hangs on the main thread

Inspect whether the worker dispatches to `Main` while the main thread is blocked waiting for it. `Main.immediate` can remove the hang by avoiding a queued dispatch when already on the main thread.

Check that the change matches the intended execution semantics rather than blindly replacing dispatchers. Reaching assertions is only the first gate. Deliberately break the expected behavior and show that those assertions fail; otherwise removing the hang can leave a test that checks nothing.

## Plain Compose runtime tests stop at android.os.Trace

A pure JVM test that drives Compose runtime (composition, disposal) in an Android module can fail in `Trace.beginSection` before reaching the logic under test. Run such tests under Robolectric with a supported SDK. With `useJUnitPlatform` import `org.junit.Test` explicitly, otherwise `RobolectricTestRunner` is not applied.

## Manual ComposeView: a static tree does not prove recomposition

With a hand-made `ComposeView` under Robolectric, a screen that looks right and semantics actions that "work" do not
prove a recomposition happened: `idleFor` and `Snapshot.sendApplyNotifications()` can leave the old tree. For tests
of state transitions give the view an explicit `Recomposer` on a `BroadcastFrameClock`
(`setParentCompositionContext`), run `runRecomposeAndApplyChanges()` in a scope, send frames in the settle step, and
cancel the recomposer and the scope at the end.

## Values kept out of saved state: search Parcelables too

A check that a value is not in saved instance state must look beyond strings and nested Bundles: Compose
`rememberSaveable` values can sit inside a Parcelable (`State.value`). Marshal the Parcelable and search the bytes for
the marker in UTF-8 and UTF-16LE. Negative control: temporarily put `rememberSaveable` back and confirm the check
finds the marker.

For `SavedStateHandle`, take the Bundle from `handle.savedStateProvider().saveState()` (`@Suppress("RestrictedApi")`
in the test), pass it through a Parcel and restore with `SavedStateHandle.createHandle(bundle, null)`. Search the
marker in the values and in the Parcel bytes in UTF-8 and UTF-16LE; also assert that a field meant to be saved comes back.

## Version name and code in a library module

`BuildConfig` of the app is not visible from a library module. To test a "version X (N)" string there, install a fake
package: `shadowOf(context.packageManager).installPackage(PackageInfo().apply { packageName = context.packageName;
versionName = "1.2.3"; longVersionCode = 42 })`.

## ImageDecoder returns nothing in LEGACY graphics mode

Under Robolectric's default `GraphicsMode.LEGACY`, `ImageDecoder` on a real PNG can yield an empty result while
`BitmapFactory` decodes the same file. For code that decodes an image picked by the user, annotate
the test with `@GraphicsMode(GraphicsMode.Mode.NATIVE)` and add a positive control decoding the same file.

## Report coverage in two parts

- Proven: the precise branch, assertion, and selected/full-module run used.
- Not proven: Android provider integration, device behavior, real text layout, lifecycle events the shadow fired on its own (a clipboard listener fired without ON_RESUME, so the ON_RESUME path stayed unproven), or scheduling paths not exercised.

A green harness test is useful only within that stated boundary.

## Free space and fsync under Robolectric

`android.system.Os.fstatvfs` can return null instead of `StructStatVfs` under Robolectric. Separate
"how much space is free" from the write path and inject capacity in tests, including zero; keep the real file and
the real `fd.sync()`. To prove that a failed `sync` is not reported as success without filling a disk, write to a
descriptor of `/dev/null`: the write succeeds and `sync()` throws `SyncFailedException` - assert that exact type.

## Whole module on one language, Room close hang, same English word twice

To pin a whole module instead of annotating every class, put `qualifiers=de` into
`src/test/resources/robolectric.properties`. A class-level `@Config(qualifiers = ...)` replaces that value, it does not
add to it, so such classes need the language prefix themselves (`de-w360dp-...`).

After translation, a noun and a verb can become one English word (a screen title "Search" and a button "Search"),
and `onNodeWithText("Search")` finds two nodes. Make the screen title longer ("Search in files") rather than weakening
the finder.

A Robolectric test with Room can hang for good in `tearDown` on `db.close()`: the log stops growing and the test JVM
uses no CPU. `jstack <pid>` shows the "SDK N Main Thread" waiting. It can be random; diagnose with jstack before chasing
the code under test.
One cause: the first background transaction is still in `onOpen` while `close()` runs. `close()` holds
Room's write lock and waits for SQLite's ProcessLock; `onOpen` waits for Room's read lock. Fix in the fixture, not by
dropping `close()`: open the temporary database synchronously (`openHelper.writableDatabase`) before the ViewModel
is created.

## Full-disk tests: insert lies, delete throws

`SQLiteDatabase.insert()` swallows `SQLException` (including SQLITE_FULL) and returns -1; `delete`, `update` and
`execSQL` throw. A "disk full" test that only inserts passes before the fix - exercise delete/update. Under
Robolectric a real SQLITE_FULL comes from `PRAGMA max_page_count = <page_count>` plus `execSQL` inserts until
`SQLiteFullException`; a `delete` that needs no new pages still succeeds, so to make it throw, make the database file
and its directory read-only after creation (a `ContextWrapper` whose `getDatabasePath` points to a temp dir;
`Assume` not root, since root ignores the permissions - and say so, such a test is skipped in root containers).

## Resources of the other language in one test

To compare with the text of another language, load that language's resources directly:
`context.createConfigurationContext(Configuration(context.resources.configuration).apply { setLocale(locale) }).resources`.
It works under Robolectric and needs no
extra dependency. A row whose text is replaced by `clearAndSetSemantics { contentDescription = ... }` has no
`SemanticsProperties.Text` in the tree: collect both ContentDescription and Text and check the spoken text, not
the exact visual text.

## Simulating a database that cannot open or write

No files or permissions needed: `Room.inMemoryDatabaseBuilder(...).openHelperFactory(...)` with a wrapper around
`FrameworkSQLiteOpenHelperFactory` (`SupportSQLiteOpenHelper by real` with an own `writableDatabase`, and
`SupportSQLiteDatabase by real` whose `beginTransaction*` throw `SQLiteFullException` or `SQLiteDiskIOException`).
sqlite-framework is already on the test classpath with room-runtime, no new dependency.

An uncaught exception inside `viewModelScope` does not fail the test by itself. To make a crash red, install
`Thread.setDefaultUncaughtExceptionHandler` and the current thread's handler, collect throwables, assert the list is
empty; wrap `ShadowLooper.idleMainLooper()` in try.

A keystore-backed key under Robolectric's JVM PKCS12: `getKey(alias, null)` returns nothing for an entry stored
with `PasswordProtection`. Store it with `keyStore.setKeyEntry(alias, key, CharArray(0), null)` instead. Replacing
`viewModelScope.launch { }` with an own wrapper breaks every `return@launch` inside (`'return' is prohibited here`):
grep and rename to `return@<wrapper>` before the slow build.

A large shared Robolectric run can accumulate JVM state and run out of Metaspace in a way that looks like UI idle
timeouts or hangs. `forkEvery = 1`, one worker and explicit heap and Metaspace limits let unchanged screen tests
pass; read the thread stack before calling a pause a hang (a deliberately slow computation looks like one).

## A stub that creates a ViewModel without its dependency poisons the rest of the run

A placeholder screen or test host that instantiates a ViewModel through the injection helper
(`hiltViewModel()`) even when one of the dependencies it needs is missing leaves that ViewModel - and the
injected graph behind it - alive in the shared test JVM. The visible damage appears much later: from some
moment on, unrelated classes fail with an idle-timeout exception, and the class that fails first is usually not
the one that poisoned the run.

- Make the optional dependency nullable in the stub and **do not create the ViewModel when it is null**. The
  block that needs it is skipped; the screen renders nothing instead of rendering a half-injected ViewModel.
- Assert that behaviour, not the absence of a crash: with the dependency absent, no ViewModel is created and
  the block is not shown. A test that only checks that the call did not throw proves nothing - the ViewModel was
  created anyway and will fail in another class.
- Do not repeat the full run blindly while the cause is unconfirmed: check the stub first, then run the affected
  class alone, and only then the full run.

Recognition: idle-timeout exceptions appear in classes that do not touch the new code, from a certain point to
the end of the run, and the first failing class changes between runs. That pattern points at a stub that built
something it had no dependency for, not at the class that failed first. The
[AppNotIdleException section](#appnotidleexception-from-some-test-to-the-end-of-the-run) below gives the general
procedure for that symptom.

## AppNotIdleException from some test to the end of the run

In a full run of a module with many screen tests, tests on the Compose rule can begin failing after 60 s each with
`AppNotIdleException`, from some moment to the end of the run. It looks like a mass failure in other people's classes,
and the run hits its time limit. A thread dump shows the main thread spinning in `ComposeIdlingResource.isIdleNow`:
Compose believes work remains. Writes into the global snapshot that nobody announced are a possible cause; this is
not established. A few failures on a branch and none in a handful of runs on main, under different load, do not settle the question:
report it as unresolved, neither blaming nor clearing the branch.

- Take a thread dump of the stuck JVM before any theory; the first failed class is not the culprit by itself.
- A test that must not depend on this can run the real screen without the Compose rule, read nodes from the semantics
  tree and assert state values.
- When checking mutants, confirm that each failed for the intended reason and not with this exception.

### Flaky vs reproducible: decide before fixing

When the only failure in a run is `AppNotIdleException` (or another flaky symptom that appears intermittently):

1. Compare the failing output with a snapshot of a known-good run. If the failure pattern matches a previously seen
   flaky signature (same exception, same load conditions, no code path change in the failing class), treat it as flaky.
2. If flaky: document the residual risk in the review notes (exact exception, count of occurrences, conditions under
   which it appears) and leave the code unchanged. Do not "fix" a flaky failure by adding delays, retries, or
   suppressions — this hides the signal.
3. If reproducible (the failure appears on every run, or only on the branch and not on main under the same conditions):
   fix only the code in the scope of the change and show with a test that the cause is addressed. Do not expand the fix to neighbouring
   modules or pre-existing debt.

## Accessibility matrices under Robolectric

ATF, when it builds the hierarchy from Views, skips the Android U virtual-node branch under Robolectric. For Compose an
empty successful pass proves nothing: assert that the semantics tree is not empty and keep deliberately broken
components that must fail. A large NATIVE-graphics matrix (screen x language x theme x font) inside one JUnit method
keeps hundreds of Activities alive and ends in OutOfMemoryError; make each combination its own parameterised test so
Robolectric resets between them, instead of raising the heap. Guard the parameter count against the real screen
registry so a new screen cannot be skipped silently.

## Robolectric leaves Conscrypt in the JVM security providers

Robolectric tests add Conscrypt to the shared `Security.getProviders()` of the test JVM. A plain JUnit TLS test on
127.0.0.1 run later in the same suite fails ("Unexpected end of file from server") while passing alone; forcing
SunJSSE fails even earlier (NamedGroup). For the test's duration, remove the non-JDK providers and restore exactly
the saved list and order afterwards. To tell an old failure from a new one, run the same suite on a `git archive` of
the main branch unpacked to a separate folder.

## Looper clock, environment checks on the build host

- A ViewModel with `delay()` in viewModelScope: `ShadowLooper.idleMainLooper()` without arguments does not move the
  Looper clock in PAUSED mode and the test hangs until timeout. Use `idleMainLooper(20, TimeUnit.MILLISECONDS)` in
  the wait loop.
- Code that inspects the file system or PATH sees the build host, not a device, so an environment check can fire in a
  test and change the screen asynchronously. Feed such facts through an injected source and replace it in the test.
- Raising the Room version breaks old tests that compare the migrated version with a literal; grep
  `readableDatabase.version` in the module's tests before the run.

## JUnit Vintage + Jupiter: a Robolectric class needs org.junit.Test

In an Android module with useJUnitPlatform and JUnit Vintage, a class run by RobolectricTestRunner must annotate its
methods with org.junit.Test, not kotlin.test.Test, when kotlin.test is bound to Jupiter. Symptoms in one XML: Jupiter
executed the method without Android substitutions (Bitmap.createBitmap not mocked), while Vintage reported No runnable
methods. If pure Jupiter tests sit nearby, keep kotlin.test.Test for them and import org.junit.Test under an alias for
the Robolectric class. Verification: the target XML after the fix contains exactly one executed test without
initializationError; confirm with a full module run.
