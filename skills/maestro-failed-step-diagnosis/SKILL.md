---
name: maestro-failed-step-diagnosis
description: "Diagnose failing Android Maestro flows using commands.json, screenshots and hierarchy dumps: checked-state false positives, stale APKs, inaccessible Compose FABs, a Compose button whose enabled state is not on its text, a tap on a field label placing the cursor mid-text, Chrome first-run and app-chooser windows, an empty accessibility-service list under the driver, PhotoPicker selectors, and a flow hanging at 'Waiting for flows to complete' when the driver may not have come up after a cold emulator boot. Also use for device-free syntax versus fixture assertion checks, scrollUntilVisible positive controls, and run-directory hygiene against stale logs."
---

# Diagnose the failed Maestro step, not just its selector

A missing selector does not prove an application defect. Establish the actual build, screen and accessibility node before changing code or weakening the flow.

## Find the exact evidence

Open the screenshot and screen hierarchy belonging to the failed command. Resolve takeScreenshot output from commands.json: in some runner versions it lives under takeScreenshot/, not screenshots/. Do not select an arbitrary image by a broad glob. Artifact layouts can vary by runner version. Keep command index or status with each screenshot and hierarchy dump so evidence from an earlier successful step is not mistaken for the failure.

## Every flow fails in under a second: the driver, not the app

If each flow fails in about 150 ms with `DeviceServerDiedException: Device server died during 'deviceInfo'`, the Maestro driver on the device is not running; the application was never touched. One cause: after an emulator boot with a screen-lock PIN, the driver instrumentation was started before the user unlocked, and logcat shows `SecurityException: Package dev.mobile.maestro is not encryption aware`. The stale `am instrument` process then keeps every later attempt failing, even after unlock.

1. Check `adb -s "$SERIAL" logcat -d | grep -i "encryption aware"` and `adb -s "$SERIAL" shell ps -A | grep app_process`.
2. Unlock the device user first (`getprop sys.user.0.ce_available` is `true`, keyguard not showing).
3. Only on a device this run provably owns (the run allocated it and no other run is attached to the same serial): `adb -s "$SERIAL" shell am force-stop dev.mobile.maestro; adb -s "$SERIAL" shell am force-stop dev.mobile.maestro.test`, then remove only this run's own forward port (`adb -s "$SERIAL" forward --remove tcp:<port>`); never `adb forward --remove-all` - on a shared host it kills other runs' port forwards. If ownership is not proven, do not force-stop: a neighbouring run may share the device.
4. Positive control before the suite: `maestro --device <serial> hierarchy` prints a JSON tree.

Do not count such a run as application failures.

## Merged switch rows expose text as content-desc

A Compose row merged into one switch node (label, hint, `Role.Switch`) can appear in the hierarchy with `text=""` and `content-desc="Label. Hint"`. A dump grepped only for `text=` makes the row look absent, and an exact `tapOn: "Label"` fails. Grep `content-desc` and `checkable="true"` nodes, and select with a regex such as `"Label.*"`.

## Verify the APK before explaining a repeated failure

If a semantics change produces the same failure, compare:

- SHA-256 of the new APK build;
- SHA-256 of the previous APK build;
- SHA-256 of the installed base APK, located with adb -s "$SERIAL" shell pm path <package>;
- lastUpdateTime from adb -s "$SERIAL" shell dumpsys package <package>.

An install runner installs the file supplied to it, not the current source tree. If source changed but the APK is byte-identical, rebuild and verify the APK instead of changing the implementation again. Record source revision and APK identity with the live run. For split installations, inventory the relevant installed splits as well; one base hash does not describe all installed code.

## A label and its checked state may be different nodes

A selector combining text: "Enable feature.*" and checked: true can fail even when the switch is on. The label TextView may have checked=false while a separate, unnamed switch carries checked=true. Changing the assertion to checked: false then produces a false pass against the label.

1. Locate both the text node and the state-bearing node in the failed-step hierarchy.
2. Determine which node the selector actually selects.
3. Repair application semantics so the intended selectable node exposes both an identifying name and its checked state, rather than weakening the state assertion. A selector for the actual control can help diagnose node ownership, but it does not by itself repair a missing accessible name.
4. Accept the repair only after a new-build device run and hierarchy dump confirm that the selected node carries the name and state together.
5. Exercise both switch states on that same control. A passing checked:false assertion against the old label is not a negative control.

Code or documentation saying that contentDescription should map to accessibilityText does not substitute for the resulting hierarchy. Without a device, this remains unverified.

## A button's enabled state is on the button, not on its text

The same split applies to `enabled`. A Compose button is a clickable node with the text as a child, and `enabled` is carried by the button node. So `text: "Save"` with `enabled: true` selects the text, which is no proof about the button. Select the button through its child: `containsChild: "Save"` with `enabled: false`. To assert the button is available, assert that the disabled one is not visible, next to a check that the text is visible.

## Other selector traps

- **Clearing a field:** a tap on the field's label puts the cursor in the middle of the value, so `eraseText` leaves the part after the cursor. Tap the value end instead: the field itself with `point: "98%,50%"`, then `eraseText`.
- **Chrome as a link source:** a first start shows its own windows, such as a notifications prompt ("No thanks"), which block a flow that only wanted to tap a link. Dismiss them as optional steps. When a custom-scheme link opens the app chooser because more than one installed package handles it, disable the other package with `pm disable-user` for the scenario's length, and enable it afterwards. Do this only on a dedicated test device the run owns - on a shared device it can leave somebody else's handler disabled. Record the package's prior state first, and restore it even when the scenario fails or is interrupted (a trap/finally path, not only the happy end): a disabled package that outlives the run is a device change nobody asked for.
- **Accessibility services under the driver:** while a `UiAutomation` connection without `FLAG_DONT_SUPPRESS_ACCESSIBILITY_SERVICES` is active, the system returns an empty list of enabled services. Maestro and `uiautomator dump` connect this way. This comes from reading the Android sources and was not confirmed on a device. So a screen that reacts to third-party services may look as if none exist: stop the driver before that part, and let a test service log what it saw, with fixed labels only.
- **Extended FAB:** clearAndSetSemantics can remove the visible label from accessibility. Inspect the Extended branch and expose an appropriate contentDescription if needed. Verify its name in the live hierarchy after the change.
- **Password entry:** tapping a field label can position the cursor in the middle. eraseText deletes backward and can leave trailing characters. Targeting the password mask and checking its expected length can show that the entry is complete. Check field contents and cursor position before editing, then verify the resulting value before submitting; mask length alone does not prove character identity. Backward deletion from the middle leaves a suffix, so do not treat a successful eraseText command as proof that the field is empty.
- **PhotoPicker:** a broad (?i)photo.* selector can hit the Photos tab, not an image tile. In some versions the tile uses icon_thumbnail. Inspect the current platform hierarchy rather than assuming that ID is universal.
- **Launch state:** launchApp without clearState may encounter a cold start and a PIN screen. Confirm the required screen before acting; retaining data and reaching the intended state are separate concerns.

## Separate syntax from execution

Without a device, report syntax and any fixture-based assertion checks separately; neither is a live run. Run the syntax check on an intentionally invalid command once: it must exit non-zero, otherwise it cannot reject invalid input. Verify string-selector checking handles plurals, format substitutions and resource item elements if a custom checker is used.

For a shell wrapper the syntax check is `bash -n <script>`. `bash -s < <script>` is not a syntax check: `-s`
reads commands from standard input and **executes** them, so the redirected wrapper runs.

## Execute fixture assertions rather than search for their names

When a local XML hierarchy fixture and assertion evaluator are available, execute the intended assertion against both a correct observed state and an intentionally wrong one. The wrong fixture must produce a nonzero exit code. Mutate the assertion as well and show that its outcome changes as expected.

Searching YAML for `assertNotVisible` proves only that a command is present. An invalid Maestro command is a syntax negative control, not an assertion negative control. Keep syntax results, fixture evaluation results, and device execution results as separate evidence. A custom evaluator proves only the subset of semantics it implements; document that subset rather than calling it Maestro execution.

## Require a scrolling positive control

Before rerunning an entire `scrollUntilVisible` flow, establish what the observation tool can see. A dump with `scrollable=0` or missing text does not prove that the UI or scrolling is absent. Use content that actually exceeds the viewport as the positive control: a one-row LazyColumn is not an overflowing list.

A label shared by a FAB and a sheet heading does not prove that the sheet opened. Identify the sheet through distinct hierarchy evidence. Before a coordinate gesture, prove that its bounds belong to the intended content using the current hierarchy. If those bounds cannot be established, stop with `INCONCLUSIVE` rather than invent coordinates.

Separate the observation from its proposed cause. Source code and Robolectric results can explain a hypothesis, but neither demonstrates a gesture's effect on an Android device. Device-free fixtures do not establish live scrolling.

A syntax or fixture pass is not a live pass. Completion requires the corrected flow on the intended APK and device, with the failed step's hierarchy and screenshot preserved, or an explicit statement of what remains unverified.

On a screen with continuous animation (a progress ring) `tapOn` waits for the screen to settle, up to about 10 s on
a slow emulator, and a 4 s snackbar is gone before the next assertion. Give such taps `waitToSettleTimeoutMs: 1000`.
System app labels differ by API level and locale (for example the search icon in DocumentsUI); match all variants or
branch by level.

## A green run can hide a retry and a stale shared step

- A retry inside the flow driver ("expected text missing, tap again") can mask a real intermittent product failure. Search the run log of green runs for "retry" lines and for `[Failed]`; the output folder keeps only the last attempt, so the first failure's screenshot is overwritten. Compare the run time with the history of the file fixed later (`git log -S` on the call).
- When a change adds rows to a screen, fields below move off the viewport. If the author fixed only their own flow with a scroll, grep every flow directory for the same `tapOn` without a scroll (a nearby comment often says "moved below the screen") and rerun one neighbour on the fresh main branch.

## Leftover driver and system pickers

A failed `maestro test` leaves `dev.mobile.maestro` and `dev.mobile.maestro.test` running; a later `uiautomator dump`
then exits 137 or reports "could not get idle state". Force-stop both packages before any dump - addressed to the
run's own device (`adb -s "$SERIAL" ...`) and only if this run provably owns it, otherwise a neighbouring run
on the same device is interrupted.
A `tapOn` that opens the system file picker (SAF "save" dialog) may not return, or may not see the picker within 20 s
although it is on screen. Fall back to adb: dump, find the button by `(?i)save`, `input tap` its centre, then wait
for the app's result text.
`DeviceServerDiedException` in the middle of a flow, on `inputText` into the DocumentsUI search field, repeated on
retry, is the driver dying inside the system picker, not an app defect. Do not count it against the app: prove the
same behaviour with a JVM screen test, pick another flow that crosses the changed screen, or reach the file by
navigating folders instead of typing into the picker search.
To prove an item was added, compare a count the app reports instead of
scrolling for the new row: a row appended at the end of a long list can stay out of reach and look like a defect.

## DocumentsUI grid search: narrow the query to the target file

A Maestro flow that searches the system file picker (DocumentsUI) with a prefix shared by several fixtures can fail
`extendedWaitUntil`/`assertVisible` although `adb push` succeeded. In grid view only about four tiles fit on screen;
items below the fold are absent from the hierarchy (RecyclerView), and search results are ordered alphabetically.

Diagnosis: the failed step's hierarchy dump shows only the visible tiles, and sibling flows with the same broad query
pass because their files sort earlier. The canary is that the failing file is the last one alphabetically among the
fixtures sharing the query.

Fix: narrow the search to a unique prefix of the specific target file so it lands in the first few results. This is
faster and more stable than `scrollUntilVisible` for this case.

## A negative control after a link is meaningless until the link is handled

In Maestro `openLink: <scheme>://<host>` on a scheme nobody registered may not fail: nothing starts, and a following
`assertNotVisible` is green forever. A check that some screen is not shown then passes although nothing was tested.

1. Before a negative control on an external link, find the scheme's `intent-filter` in the manifest of the built
   variant. No registration means the link is not handled.
2. Require a positive control first: a link that must open a screen opens it, with a checkable marker.
3. A step that is green only because the feature is absent does not go into the flow.

## Red flows on a test host: code regression or environment

1. Do not trust one run: rerun only the failed flows. Two reds in a row on the same steps mean stop rerunning and read
   the artifacts. A run blocked by the environment is evidence too: record its final exit code and the artifact or log,
   with the exact error and its place; a retry needs a new fact (a fix, a changed environment), not hope. Report the
   blocked result honestly instead of looping launches.
2. Read the screen hierarchy dumped at the failure (per flow, per step). It separates "the element is absent on the
   right screen" from "the flow is on the wrong screen" (for example a back action that left settings for the home
   screen).
3. Separate code from environment with three runs: suspect code on the suspect emulator (red), the same code on another
   emulator, the pre-change code on another emulator. Last two green: the environment of the first one is broken.
   Pre-change code red as well: a shared environment fault. Only the new code red on both emulators: a code regression.
4. Rebuild the APK after every revert or restore of files; a runner that takes the ready APK from the build
   directory does not see refreshed sources.
5. Filter long Gradle output with `grep -E 'FAILED|BUILD'`, not `tail`, and record the failed task name at once;
   otherwise a rerun is needed only to learn it.

The method costs about three emulator runs; use it when the red repeated and a false "regression" or false "flake" is
expensive.

## A flow that hangs at "Waiting for flows to complete...": check whether the driver came up

A run ending in a timeout whose last log line is `Waiting for flows to complete...` and whose last
commands.json entry is stuck in status RUNNING, not FAILED, is not an application failure. One hypothesis after a cold
emulator boot (`-no-snapshot`): the Maestro driver on the device never started, so the flow hangs instead of failing.
Timeout and RUNNING alone do not prove that cause — a wedged application or a dead host-side process look the same.
Confirm the hypothesis with evidence independent of the hung run before blaming the driver: a separate
`maestro --device "$SERIAL" hierarchy` on the same device (hangs or errors when the driver is absent), logcat for the
driver instrumentation, or `adb -s "$SERIAL" shell ps -A | grep app_process` showing no live instrumentation.

Positive control before the suite, retried because a cold boot settles slowly. Keep the hierarchy output for
diagnosis, address adb to the one device, and remove only this run's own forward port - clearing every forward
kills other runs' port forwards on a shared host:

```sh
RUN_DIR=...; PORT=7001   # the forward port this run created
RUN_AVD=...              # the AVD this run started itself; leave empty if it did not
owned() {   # true only for the emulator this run started
  [ -n "$RUN_AVD" ] &&
    [ "$(adb -s "$SERIAL" emu avd name 2>/dev/null | head -n 1 | tr -d '\r')" = "$RUN_AVD" ]
}
ok=""
for i in 1 2 3; do
  if timeout 90 maestro --device "$SERIAL" hierarchy > "$RUN_DIR/hierarchy-control.json" 2>&1 \
     && [ -s "$RUN_DIR/hierarchy-control.json" ]; then
    ok=1; break
  fi
  if ! owned; then
    echo "$SERIAL is not proven to belong to this run, nothing was stopped" >&2
    exit 1
  fi
  adb -s "$SERIAL" shell am force-stop dev.mobile.maestro
  adb -s "$SERIAL" shell am force-stop dev.mobile.maestro.test
  if adb -s "$SERIAL" forward --list | grep -q "tcp:$PORT "; then
    adb -s "$SERIAL" forward --remove "tcp:$PORT"
  fi
  sleep 5
done
if [ -z "$ok" ]; then
  echo "driver control failed after 3 attempts, see $RUN_DIR/hierarchy-control.json" >&2
  exit 1   # do not start the suite: every flow would hang, not fail
fi
```

The control must be positive: the command has to succeed and leave a non-empty hierarchy dump. A retry loop that
redirects everything to /dev/null proves nothing and throws away the diagnostic output. The loop must exit non-zero
when all attempts fail; otherwise the suite starts against a dead driver and every flow hangs to the timeout. Verify
the guard with a stub: put a fake `maestro` (always exit 1) and a fake `adb` that logs its arguments first in PATH,
run the snippet, and assert a non-zero exit, no `forward --remove-all` in the log, cleanup limited to the run's
own port, and no `force-stop` at all when the AVD name does not match. Do not count a hang of this shape as application failures.

## Use a fresh output directory per run

If the runner writes per-run journals into a fixed directory, point each run at a fresh directory instead of
emptying the shared one. Deleting the fixed directory's content before a run assumes you own the path, that
no parallel run is writing there, and that none of the journals are the only record of an earlier failure -
one of those is usually false, and the deleted evidence is unrecoverable. A fresh per-run directory removes
stale evidence just as well: otherwise the short summary and the directory can show logs of the previous run, and a "failed step" can be diagnosed
from stale evidence.

## A scenario written without running it

When no emulator is available, write the complete scenario file with test data from the requirements and the layout of
neighbouring flows. Mark what is unknown as an explicit assumption, leave binding to the live screen for later, and
state that the scenario was never run.

## A series of different failures in one flow: stop and read the whole flow

When a flow fails at a *different* step each run (scroll, keyboard over a button, focus landing in the wrong field, dialog not closed), the "one new tap - one new run" loop wastes runs and never converges. Stop launching and do a full static pass first: walk the flow's sources against the saved hierarchies and states end to end - transitions after object creation, dialog dismissal, scroll position, picker hand-off, cold restart. For every step write the expected screen and the basis for it, then verify the whole chain, not only the last failure. Only then make the minimal fix and prove it.

Two companion rules:

- An unintended value in a saved snapshot is not a fixture. If a field shows a value nobody set (the input meant for another field landed there), trace through the saved hierarchy why the routing happened and which assertions prove the intended values were preserved. Do not bless the accident.
- Fix visibility, not the assertion: bring the target back into the visible area (scroll, dismiss the keyboard) instead of deleting or weakening the check that caught the defect.

## A watchdog timeout before the first scenario step is absence of execution, not a red result

Distinguish by the last reached step and the logs, not by the exit code alone. A run that hangs in
preparation (for example, stuck at `adb shell dumpsys window` during the first unlock until a watchdog kills it) never
executed the scenario. A watchdog timeout of this shape is absence of execution, not a failing result.

- The next start of the scenario is then its first actual execution, not a rerun after a failure.
- If the scenario does not start again, do not loop launches: report an environment problem (the hang cause,
  the device, the time window) and open a separate diagnosis ticket. Before starting, check the emulator lock and
  whether the build machine is busy.
- Keep the run's artifacts and logs in a separate working folder, outside the source branch.

A claim that "it failed before this change too" is verified by reproducing the same failure on a clean base: same
step, same exit code, same hierarchy.
