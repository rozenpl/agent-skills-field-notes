---
name: android-emulator-biometric-enrollment
description: "Prepare an Android emulator for PIN and fingerprint tests when locksettings set-pin exits 255, enrollment remains on Set up Pixel Imprint, or a flow sees the lock screen. Prove enrollment through Settings XML and screenshots rather than dumpsys sensor counters."
---

# Prove emulator PIN and fingerprint preparation

This procedure prepares a disposable test device. It does not execute or certify the application's biometric end-to-end flow. A preparation script returning zero proves only its own exit status; the Android Settings list must show the enrolled fingerprint.

## Set the lock credential deliberately

An emulator with an existing PIN can reject an unauthenticated replacement with exit code 255 and leave the credential unchanged. A sequence that works:

1. Verify the known old test credential with `adb shell locksettings verify --old <OLD_PIN>`.
2. Only after successful verification, clear it with `adb shell locksettings clear --old <OLD_PIN>`.
3. Set the intended credential with `adb shell locksettings set-pin <NEW_PIN>`.
4. Require exit code zero and later demonstrate that the screen can be unlocked.

Do not clear an unknown credential or use this reset procedure on a personal device. It changes device security state. Verify the supported command forms on the target Android version.

PINs are test secrets. The commands above are templates, not values to copy into logs. Suppress command echoing and credential-bearing arguments in captured reports; record exit codes and redacted outcomes instead. Do not save PINs in this skill, screenshots, or hierarchy dumps.

## Complete the actual enrollment UI

Start enrollment with `adb shell am start -a android.settings.FINGERPRINT_ENROLL`. Inspect the hierarchy with `uiautomator dump` after each transition. Follow the actual controls rather than fixed delays or blind taps.

A typical sequence is MORE, I AGREE, sensor prompts, Fingerprint added, DONE. Labels and intermediate screens vary by system image and locale; do not treat them as universal selectors.

During sensor prompts, use the emulator's simulated finger:

- `adb emu finger touch 1`
- `adb emu finger remove`

Repeat only as required by the visible enrollment prompt. Simulated touches before the enrollment screen is ready can cause errors without creating an enrollment.

## Prove the persisted enrollment

Open `android.settings.FINGERPRINT_SETTINGS` with `am start`. Save both the XML hierarchy and a screenshot of the fingerprint list. In an English Settings UI the entry can be called `Finger 1`, not `Fingerprint 1`; recognize both, and inspect localized labels when needed.

Nonzero `dumpsys fingerprint` sensor counters are not proof: sensors can have counters even when no fingerprint is enrolled. A list entry is positive evidence of the state that application authentication needs.

## Remove lock-screen interference

Use `adb shell svc power stayon true`, `adb shell input keyevent 224`, and `adb shell wm dismiss-keyguard` where supported. Then check the keyguard:

```bash
adb shell dumpsys window policy | grep -E '^ +showing='
```

`isKeyguardShowing` is absent from `dumpsys window` on some API levels (for example 29), so a search for it there always reads as "unlocked". No output from the command above means "unable to determine", not "unlocked". If the keyguard is showing, unlock with the test PIN through a redaction-safe input method. A wake command alone does not dismiss a credential-protected keyguard.

Confirm that the application is visible without the lock screen. Otherwise a flow may report missing application controls while correctly observing a different screen.

## Completion evidence

- Successful credential setup and demonstrated unlock, with no credential value in artifacts.
- Screenshot and hierarchy of the enrolled fingerprint in Settings.
- Application visible without keyguard interference.
- If blocked: the exact screen or step, plus XML and PNG evidence.

Without enrollment artifacts, report preparation as unproven. Run the application end-to-end flow separately and report its result separately.

## Shared emulator: the screen PIN may have changed

Parallel test tasks on one emulator change the screen lock PIN, so the value in a prepare script may be stale.
Run `locksettings verify --old <PIN>` before the enrollment wizard. Do not probe with finger touches on the lock
screen: a few failed touches lock it ("too many attempts") for a while.

API 26-27 have no `android.settings.FINGERPRINT_ENROLL` (it appears in API 28): `am start` prints "unable to
resolve" and the screen stays. Go through `android.settings.SECURITY_SETTINGS` > "Fingerprint", after
`am force-stop com.android.settings`, or a half-finished enrollment screen comes back. Wizard texts on 26: "Put
your finger on the sensor", "Move your finger slightly".
