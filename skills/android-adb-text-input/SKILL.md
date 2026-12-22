---
name: android-adb-text-input
description: "Type long text into an Android emulator field over adb and verify it reliably. Use when `adb shell input text` loses or truncates characters in a Compose field, or a uiautomator dump shows stale screen content so verification says the text is incomplete."
---

# Typing text over adb and checking it

## A stale uiautomator dump looks like lost input

`uiautomator dump` with a blinking cursor in a focused field sometimes does not rewrite the file. `cat` of the dump
then shows the previous screen, the check reports "text incomplete", and a retry appends to text that was already
correct.

- Repeat `adb shell uiautomator dump /sdcard/ui.xml` until its own output says `dumped to`; only then read the file.
  Better: dump to a fresh name each time (`/sdcard/ui-$N.xml`) so an old file can never be read.
- A retry starts from an empty field: `adb shell input keycombination KEYCODE_CTRL_LEFT KEYCODE_A`, then
  `adb shell input keyevent KEYCODE_DEL`, then type again. Never "type the missing part".

## Long strings: type in chunks

`adb shell input text` with 300+ characters into a Compose text field drops or truncates characters at internal
chunk boundaries. Type chunks of about 40 characters with a short pause, compare the field value with a fresh dump
after each chunk, and on mismatch clear and retype more slowly (smaller chunks, longer pause).

Remember the usual escaping: spaces as `%s`, shell metacharacters quoted for the device shell, not only the host one.

## Keyboard traps

- With the keyboard open, BACK can close the screen or the app instead of the keyboard, and the typed field is
  lost. Confirm input with keyevent 66 (Enter) instead.
- Tapping a field in a dialog can open the keyboard's stylus tutorial and the text goes there. Take a screenshot
  right after typing to see where the input landed.

## Tap the field, not its label

In Compose, a tap on a field's label text does not always focus the field; the typed text then lands in the previous
field. Tap the centre of the field node's bounds from the UI dump. After an app crash, close the system "keeps
stopping" dialog ("Close app") first: it blocks the next activity started by adb.

With the soft keyboard open, a tap below the keyboard's top edge (about y=1050 on a 1080x2400 screen) lands on a key
and adds a character to the field. Hide the keyboard with keyevent 111 (ESCAPE) before tapping lower controls.
ESCAPE may leave the Gboard toolbar strip on screen, which spoils screenshots of forms; for a clean screenshot
close the keyboard with KEYCODE_BACK and confirm in the window dump that no input method window is visible.

`input text` does not accept non-ASCII text. Put the string on the clipboard with a small helper
app (a clipboard-setter activity or service installed for tests), focus the field and send `input keyevent
KEYCODE_PASTE`.

## Scripting checks over adb

- `adb shell` inside `while read` swallows the loop's stdin and the loop ends after the first line. Read the list
  from another descriptor (`while IFS= read -r -u 3 r; do ...; done 3<<< "$LIST"`) or call `adb shell ... < /dev/null`.
- The same with a whole script: `ssh host bash -s < script.sh` runs only up to the first adb call, which eats the
  rest of the script from stdin. Copy the script over first (`ssh host 'cat > f.sh' < f.sh`, then `ssh host bash
  f.sh`) or give every adb call `< /dev/null`.
- A test double of adb must have the same stdin appetite as the real one. If the fake adb ignores stdin, a regression
  test for the trap above runs green on unfixed code: nothing consumes the pipe and the `while read` loop never
  starves. Teach the fake to consume stdin exactly where the real command does - `[ -p /dev/stdin ] && case "$1" in
  shell|exec-out) cat >/dev/null;; esac` - and the test starts catching the real failures (records missing after the
  first stdin-consuming call, a wrong total, a mismatch with the source log). The `-p` guard is mandatory: without
  it the fake hangs on the interactive terminal when the test is run by hand.
- In a test-harness `check()` built on `eval`, an `exit 1` inside the evaluated text ends the whole run instead of
  recording one FAIL. Wrap compound checks in a subshell `( ... )` so a failing case is recorded rather than the
  run aborted.
- Helper scripts that print node text often truncate it. To check full strings (quotes, TalkBack labels) read the
  `text` and `content-desc` attributes from the uiautomator XML dump.
- "UiAutomationService already registered" in `logcat -b crash` comes from two uiautomator dumps at once, not from
  the app. Attribute crashes by the `Process: <package>` line.
- `subprocess.run(["adb","shell","su","0","sh","-c",cmd])` loses the quoting: adb joins argv with spaces and the
  device shell re-parses it, so `sh -c grep -rl ...` runs grep with no pattern and `sh -c ls /path/*.db` lists `/`.
  Results are silently wrong: a search can report zero matches because it never searched. Pass one string:
  `["adb","shell","su 0 sh -c " + shlex.quote(cmd)]`. Test the helper on a multi-word command first
  (`getprop ro.debuggable` must return one value, not the whole property list).
