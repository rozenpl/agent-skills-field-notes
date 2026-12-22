---
name: android-compose-screen-test-harness
description: JVM (Robolectric) tests of real Jetpack Compose screens with navigation, file pickers, Activity and configuration recreation and database writes, without Hilt testing artifacts. Use when a screen test needs a real ViewModel without Hilt, when a file picker (SAF, ActivityResultRegistry) must be driven from a test, when state must survive rotation or recreation (StateRestorationTester, scenario.recreate), when a cancellation or a crash must land at an exact SQL statement, when a test must hold a database transaction in the middle, when clicks on rows silently do nothing, when a DisposableEffect callback is reported twice, when the real MainActivity with Hilt must start under Robolectric, or when a JVM test and an emulator flow disagree about the same feature.
---

# Compose screen tests on the JVM

These recipes keep the real screen and the real ViewModel under Robolectric and replace only what the JVM cannot provide.

## Green screen tests do not prove the screen is wired in

A screen test hosts the composable directly (`setContent`, a test `NavHost` entry), so it stays green even when
production navigation never routes to the screen. A release can ship settings screens with green screen
tests while no entry point calls them; the end-to-end scenario then fails with a "not connected" message after
the change is already merged.

Before accepting a screen change, search for callers of the screen function across the whole source tree, not in
the author's description: zero calls outside the declaration file mean the user-facing criterion is not met. The
test harness is precisely what hides this — it supplies the entry that production lacks.

Recognition: the diff contains the screen composable and its tests, the activity or route graph never mentions
its name, and the end-to-end scenario exits non-zero saying the screen is not wired. The fix is a navigation entry,
not more screen tests.

## Real ViewModel without Hilt testing

- Most screens take `viewModel: X = hiltViewModel()` as a parameter. Pass a ViewModel constructed by hand: `XViewModel(repo, SavedStateHandle(mapOf(ARG to value)))`. No `hilt-android-testing` is needed.
- Inside a `NavHost`, create it in the back-stack entry with `viewModel { XViewModel(ctx, repo, prefs) }`; then the ViewModel store belongs to the entry, as in production.
- To dispose a composable without a `NavHost`, host it in `when (state)` inside `setContent` and flip the state; disposal produces exactly one extra callback.

## Driving the file picker

Provide your own `ActivityResultRegistry` through `CompositionLocalProvider(LocalActivityResultRegistryOwner provides owner)`. Its `onLaunch` counts launches and stores the request code; the test calls `dispatchResult(code, uri)` when it wants the file "picked". The file itself is a `content://` Uri registered with `shadowOf(contentResolver).registerInputStream(uri, stream)`.

Counting launches exposes a common defect: `LaunchedEffect(Unit) { picker.launch(...) }` without a saved flag relaunches the picker after rotation, and "back" from the second picker closes the whole flow. Anything launched from `LaunchedEffect(Unit)` must be guarded by `rememberSaveable` or ViewModel state, and a recreation test must assert the launch count.

## Recreation and background

- `StateRestorationTester` over the `NavHost` keeps the same ViewModel (the store lives in the Activity) and restarts `LaunchedEffect(Unit)`; use it to test saved UI state.
- `rule.activityRule.scenario.moveToState(CREATED)` then `RESUMED` simulates going to background and back; `scenario.recreate()` is the configuration change.
- None of these is process death: the process, its singletons and in-memory database stay alive. A claim about surviving process death needs a separate test that rebuilds state only from the saved bundle and persistent storage, or a device run; these tests do not support it.
- If the Activity holds a `lateinit` field injected by Hilt, read it after the scenario starts, not in the test constructor.
- Some form values must survive rotation but never reach the Bundle (for example a one-time delivery comment in an order
  form). Keep such a value in a ViewModel scoped to the navigation entry and clear it in `onDispose` when
  `!activity.isChangingConfigurations`. Test: `recreate()`, then search the saved Bundle and its Parcel bytes for the
  value in UTF-8 and UTF-16LE.
- A function reference `rule::setContent` passed where a composable lambda is expected can fail in Robolectric with
  `NoClassDefFoundError: ComposableFunction0`. Put the lambda in `val content: @Composable () -> Unit` and pass that.

## Clicks that silently do nothing

A screen wrapped in `verticalScroll` composes off-screen nodes, but `performClick()` on a node outside the viewport does nothing and raises no error. Call `performScrollTo()` before every click on rows, buttons and toolbar icons in scrollable screens. When a change makes the screen longer, old tests that clicked the bottom button start failing for this reason, not because of a regression.

## Holding the database at an exact statement

- `Room.inMemoryDatabaseBuilder(...).setQueryCallback(QueryCallback { sql, _ -> ... }, Runnable::run)` calls back synchronously *before* each statement. Count statements by table to pick the exact one, then cancel the scope there (`vm.viewModelScope.cancel()`) or block on a latch.
- A latch on the first `INSERT` into the target table holds a write in the middle of its transaction. Prepare anything else that reads the database *before* engaging the latch: a read from the same in-memory database while the transaction hangs can break the other transaction with "no current transaction".
- Check whether cancellation inside a transaction is observed, and what the user sees when the write commits after the ViewModel is gone. If the user must see the outcome, the outcome needs an owner that outlives the ViewModel (see below).
- Delays in the code under test (`delay(160)`) are advanced with `shadowOf(mainLooper).idleFor(...)`, not `idle()` plus `Thread.sleep`.

## An outcome that must survive the screen

When a write must finish atomically and its result must be shown even if the screen is gone, keep the operation in an application-scoped owner (a singleton with its own scope) and hold the result as `pending` until the UI calls `acknowledge(id)` after it actually showed it (a suspend show inside `repeatOnLifecycle(STARTED)`). A cancelled show simply shows again; no counters are needed. Tests then check: result pending while backgrounded, shown on return, gone after acknowledge.

## Effects reported twice

A callback driven from a `DisposableEffect` keyed on the step fires on dispose (`false`) and again from the new effect (`false`). Assert the compressed sequence of changes (`true, false, true`), not the raw list of calls. A useful mutation for this test is a `remember` flag "already reported true" that suppresses the second `true`.

## Camera decode without a camera

Feed the decoded value straight into the ViewModel (for example `vm.onScanResult(text)`) on the UI thread, then wait for the next state with real time when Room is involved; the preview arrives asynchronously.

## The real MainActivity with Hilt

The real Application with Hilt can start under Robolectric if everything it touches at startup is available. When it fails on `AndroidKeyStore`, install a test security provider named `AndroidKeyStore` in `@BeforeClass`, before the Application is created (see the provider recipe in [robolectric-test-boundaries](../robolectric-test-boundaries/SKILL.md)). Then `createAndroidComposeRule<MainActivity>()` works without Hilt testing.

In a module with two `dependencies {}` blocks in `build.gradle.kts`, a `val` declared in the first (for example a Compose BOM) is not visible in the second; write `platform(...)` again.

## When the JVM test and the device disagree

First compare *which entry path* each side used. For example, the JVM test enters a value through one control, which sets a flag, while the emulator flow uses another control, which does not, and the text under test appears only on the first path. Grep every call of the navigation target, run the test through the same entry as the flow, and keep a mutation of the flag as the control.

Before starting, check whether the requested check is a JVM test at all. A "full" end-to-end criterion that needs an emulator cannot be met in a container without KVM; prepare the script and runbook for whoever has the device and report that part as not executed.

## Assertion helpers

- `assertTrue(message, condition)` in Compose tests is `org.junit.Assert`; `kotlin.test.assertEquals(expected, actual, message)` puts the message last. Mixing them up compiles and gives misleading output.
- `assertDoesNotExist()` is a method on the node interaction, not an import.

## A dependency for a screen without touching the Activity

When a screen needs a service but the Activity wiring must not change: define a small `Holder` interface implemented
by the `Application`, and give the screen a parameter with a default
`(LocalContext.current.applicationContext as? Holder)?.service`. Production takes it from the application, tests pass
a fake explicitly.

## A screen gets a default hiltViewModel()

Adding a parameter with the default `hiltViewModel<...>()` to a screen breaks every test host that draws the screen
without Hilt (plain ComponentActivity, accessibility matrices): "component holder ... does not implement
GeneratedComponent" or "Cannot create an instance". Before the run, find every call of the screen in `src/test`. Fix
the test hosts, not the screen: provide a ViewModelStoreOwner through `LocalViewModelStoreOwner` whose store already
holds the model under the key `androidx.lifecycle.ViewModelProvider.DefaultKey:<class name>`.
`hiltViewModel(key = k)` stores under the key you pass, not under the default one, so a screen with a keyed model
needs its own entry for that key in the test host, or a registry-driven matrix fails with "Cannot create an instance". Add
the pair together with the new model.
`hiltViewModel()` called inside the layout, not as a parameter default, cannot be replaced by a caller at all: one row
added to a large editor can fail many matrix cases. Hoist it: the route gets the model and the layout takes plain data
and callbacks. This also makes the row testable without any model.
Feature modules without `ui-test-junit4` need `testImplementation(platform(composeBom))`, `ui-test-junit4` and
`ui-test-manifest` before a confirmation dialog can be tested there.

## Waiting for Room in a Compose test

`compose.waitUntil` does not see a Room answer from a background thread whose suspend query resumes on Main: the
condition stays false for its whole timeout. Wait in a loop of `shadowOf(Looper.getMainLooper()).idle()` plus a
short sleep, with a ceiling, as in ViewModel tests.

## Sheets and dialogs live in their own windows

`ModalBottomSheet` and `AlertDialog` create separate windows; walking only the activity's `ComposeView` misses
them. In a JVM test (SDK 34) take `android.view.inspector.WindowInspector.getGlobalWindowViews()`, measure each
window and walk its `RootForTest` - real sheet buttons and dialog text, without new Compose test dependencies.

## Scrolling, sliders and test layouts

`SemanticsActions.ScrollBy` can start a Compose animation that one `shadowOf(mainLooper).idleFor()` does not finish;
drive it with the regular `AndroidComposeTestRule` clock, and take the step from the actual container size (a fixed
step jumps over items of a short nested list). In a synthetic nested-scroll test give both lists `fillMaxWidth()`: a
LazyColumn holding only a width-less Spacer shrinks to zero once the text scrolls out, and the geometry check then
fails the test layout, not the product. A Material Slider wrapped in `clearAndSetSemantics` needs a key test of its
own: `RequestFocus` and `focused` pass while an arrow key changes nothing; check focus and the value after
`pressKey`, and flip horizontal arrows with `LocalLayoutDirection` for RTL.

## Text wrapping at large font scale

A wrap test that puts the row at full screen width can stay green under mutation: on the real screen the row sits
inside a section with padding and has less room. Put the element in the same container as on the screen and add a
positive control that the defect condition holds (longest word wider than the room), printing the numbers. Word width
differs between themes' fonts by more than the margin, so run every theme: switch a `mutableStateOf` theme inside one
`setContent` and collect results in a map keyed by theme (the layout callback does not fire again for the theme
already set). Pass a test hook for text under `clearAndSetSemantics` through a `staticCompositionLocalOf`, not a new
parameter: a new parameter changes the signature and breaks detekt baseline keys (see [android-lint-detekt-baseline](../android-lint-detekt-baseline/SKILL.md)).

## Visible is not readable

`assertIsDisplayed` passes for a button whose label has 1.6:1 contrast. For example, a Snackbar action rendered as a
nested `TextButton` takes `primary` from `ButtonDefaults.textButtonColors()` and ignores the Snackbar's
`actionContentColor`, so the inverse surface shows a low-contrast label while the functional test stays green.
Set the colour on the button or its `Text` directly, and test contrast from window pixels (see
[compose-robolectric-window-pixels](../compose-robolectric-window-pixels/SKILL.md)) in both light and dark themes. Without dependency sources, confirm which token a
Material3 default uses with `javap -c` on the `classes.jar` from the Gradle cache.

## A full-screen dialog ignores the keyboard by default

A Compose `Dialog` gets its own window in `adjustPan`: the keyboard pushes
the whole form up and the header and the save button leave the screen. Set `adjustResize` on the dialog window in a
`DisposableEffect` through `(LocalView.current.parent as? DialogWindowProvider)?.window`, and restore the original
`softInputMode` in `onDispose`. Under Robolectric check it on `ShadowDialog.getLatestDialog().window.attributes
.softInputMode`; the default value there is pan (32), so the test goes red without the effect.

## Hint text under a switch item is merged away

A settings switch row merges its semantics, so its supporting text becomes part of the row's content description
and `onNodeWithText(hint)` on the merged tree finds nothing. Use `onNodeWithText(hint, useUnmergedTree = true)`
(the parameter is `useUnmergedTree`; the Compose error message hint suggests a different name).

## The system biometric prompt is not readable under Robolectric

`BiometricPrompt` text (title, negative button) never reaches the Compose tree. A mutation such as "the negative
button went back to the old string" is caught only by a source check of the screens (no `R.string.<old>` left). On the emulator read the button with a uiautomator dump, and press it
in the same command that opened the prompt: the prompt may close by itself between two separate calls.

## A merged-tree text lookup can measure the neighbour

`onNodeWithText(...)` without `useUnmergedTree = true` can return the merged parent, so a layout assertion reads the
bounds of a neighbouring title. Such a test passed with the fix reverted. For layout and wrapping assertions use the
unmerged tree and run a mutation control before trusting the green result.

## assertIsDisplayed on a missing node says the same thing as on an invisible one

`onNodeWithText(X).assertIsDisplayed()` throws `AssertionError: The component is not displayed!` both when the node
exists but is invisible **and** when the node does not exist at all. The message is identical; the only way to tell
them apart is a second fetch — `fetchSemanticsNode()` or `assertExists()` on the same matcher gives "could not find
any node" when the node is absent.

The misleading message sends investigation toward visibility, animation and timing theories while the real cause is
that the UI element was never shown. When a test fails with "not displayed":

1. First check whether the node exists at all: `onNodeWithText(X).assertExists()` or `fetchSemanticsNode()`.
2. If the node is absent, capture the state of pending flags and the thread dump at the moment of failure (a
   temporary `catch` in the test that calls `Thread.getAllStackTraces`) — this reveals whether a background
   operation (IO, cipher init, network) is still running and has not yet set the result that the UI depends on.
3. Do not assume a visibility problem until existence is confirmed.

A related design fix: do not place the user-visible outcome (snackbar, navigation, StateFlow signal) behind a
best-effort auxiliary IO operation. Set the outcome immediately when the primary operation completes; log the
result afterwards in the same coroutine. If the outcome is set only after a separate IO step finishes, the test
assertion fires before the UI has anything to show.
