---
name: android-consent-settings-migration
description: One-time migration of privacy or consent settings in an Android app on upgrade (for example turning analytics or crash reports off by default and requiring explicit opt-in). Use when an update changes the default of a consent flag, when a "user has chosen" marker is used as proof of consent, or when a SharedPreferences migration must run exactly once and never reset a choice made after it.
---

# Consent settings migration on Android

## The "chosen" marker is not proof of consent

- A flag like `chosen=true` may be written automatically (first launch, an upgrade step, a default saved on a screen
  that the user only scrolled past). Before treating it as manual consent, grep every place in the *old* code that
  writes it. If an automatic write exists, old data cannot tell a manual opt-in from a default. In that case
  the cautious choice is to treat the old value as "no consent" and ask again; if no automatic write exists, keep the
  user's choice.

## Write the value and the migration marker together

- `SharedPreferences` publishes edits to the in-memory map before `commit()` returns. If `commit()` returns `false`,
  the current process already sees the new value while the disk does not.
- Write the new value and the "migration done" marker in one `Editor`. If the marker was not saved, the migration
  repeats after restart, which is safe only because it is idempotent (it writes the same value again).
- A failed write must not crash the app or lock the user out of their data: log it, keep sending disabled for this
  process, retry on next start.

## Order and repeat

- Run the migration in `Application.onCreate` before anything that can collect or send (crash collector, scheduled
  uploads, telemetry workers). Test that nothing is sent between process start and the migration.
- Test the three cases separately: fresh install (no migration needed, default off), upgrade from the old version
  (migrated once), and a second start after the user turned it on again (the choice survives).
- Build the upgrade test from data written by the old version's code path, not from hand-made preferences.
