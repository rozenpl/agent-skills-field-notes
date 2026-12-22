---
name: android-emulator-shutdown-durability
description: "Android emulator e2e persistence failures after adb emu kill; guest page-cache and SQLite WAL loss, sync-before-stop cleanup, and separating emulator shutdown from app process crashes."
---

# Preserve guest writes before emulator shutdown

## The failure boundary

Stopping the emulator process is not the same as shutting down Android. In some configurations the emulator log reports an ignored snapshot and an unimplemented stop path. A recently written WAL tail then remains in the guest page cache and disappears when the emulator stops without flushing it. This contaminates both the current persistence test and the starting state of later runs.

Do not generalize those log messages to every emulator version. Inspect the actual shutdown path. Guest dirty-page writeback can be delayed by tens of seconds; a fixed sleep is not a durability guarantee.

## Cleanup ordering

1. Finish the intended application writes and record their completion before cleanup. A flush cannot complete a transaction that the application has not committed.
2. While the guest is reachable, run and await successful completion of:

   ```bash
   adb shell sync
   ```
3. Request a supported orderly guest shutdown, then wait for the emulator/QEMU process to actually exit. If only a hard emulator stop is available, perform it after sync and label it as a hard stop, not a guest shutdown.
4. Put this sequence in the e2e runner's finally path as well as its success path. Record timestamps and failures; cleanup failure must remain visible even when the test itself passed.
5. Verify sync occurred before termination. Waiting after termination cannot recover discarded guest cache, and a fixed delay cannot prove process exit.

Why: syncing the host filesystem alone does not flush dirty pages still held inside the Android guest. The guest must issue the writes before the virtualization process disappears.

## Distinguish failure models

- **Application process crash:** the Android kernel remains alive and may retain dirty pages. This does not simulate loss of guest memory.
- **Emulator termination:** may discard guest caches without orderly shutdown.
- **Sudden power loss:** requires a separate durability requirement and storage assumptions. Do not claim it was proven by orderly sync-before-stop cleanup.

Record SQLite PRAGMA journal_mode and PRAGMA synchronous explicitly. WAL with synchronous=NORMAL and FULL have different commit-durability guarantees. Change to FULL only when the authorized requirement includes abrupt power-loss durability; changing it merely to hide a runner cleanup defect changes product behavior rather than fixing the test.

## Discriminating experiment

Use disposable, independent copies of the same starting state. Commit a known record, then compare restart/read-back outcomes with and without guest sync before emulator termination. Capture relevant database/WAL artifacts before and after flushing where feasible; copying live SQLite files without a consistent snapshot is not itself a valid database backup.

A count difference alone does not establish deletion or WAL loss. Correlate the missing committed record, file evidence, sync ordering, and termination logs. Preserve the unsynced branch as a negative control; do not use it as the next test's baseline.

## Completion evidence

- Guest sync completed before any hard stop, including failure cleanup.
- Emulator process exit was observed rather than inferred from elapsed time.
- Journal and synchronous modes are recorded.
- Read-back in a fresh guest confirms the expected records.
- Claims distinguish clean shutdown, app crash, and abrupt guest loss.

## Full disk: success that is not on disk

With the emulator's shared storage full, writes through `/sdcard` (FUSE) can report success while the real file in
`/data/media/0` is truncated or zero-filled: the FUSE cache shows the full size, `dd` reports all bytes written. An
app that verifies its file by reading it back through the same path sees the cached copy. Check size and hash of
the backing file as root, not the exit code or a read through `/sdcard`. In the app, write through a file
descriptor with `fsync` and treat its failure as a failed write; check free space before writing.

## "Zero free space" filled through /sdcard is not zero for the app

ext4 on `/data` keeps a root reserve (on a test image about 120 MB) that is not counted in Available, and FUSE
`/sdcard` stops accepting writes earlier than internal storage does. A disk filled through `/sdcard` still leaves the
app room to write. To reach a real zero for the app: fill as root with `fallocate` plus `dd`, then check Available in
`su 0 stat -f /data` and a write as the app's uid (`su <uid> dd ... of=<app cache dir>`) that must fail.

At a real zero:
- SQLite in WAL mode can fail already when the database is opened (`SQLITE_IOERR_SHMSIZE` on `PRAGMA journal_mode`: the
  `-shm` file cannot grow), and a truncated `-shm` can keep later opens failing. This is general SQLite behaviour: a
  full-disk test has to cover opening a database, not only writing to it.
- The system file picker (DocumentsUI) silently does nothing on SAVE, so a save through the picker cannot show how an
  app reports a full disk; leave free space smaller than the file instead of zero.
- An AVD that accepted the test PIN before a cold boot can reject it after one (`locksettings verify`: "didn't
  match"). Verify the PIN after the last cold boot before handing the emulator over; never guess, every miss lengthens
  the lockout. Way out: one more cold boot, else `-wipe-data` and prepare again, with the data loss written down.
