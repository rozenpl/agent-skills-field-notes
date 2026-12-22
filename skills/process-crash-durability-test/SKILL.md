---
name: process-crash-durability-test
description: Test that a write or transaction survives a process crash, without mistaking a graceful close, a second connection, or a throw hook inside a live object graph for a crash. Use when an acceptance criterion says a store must survive a process crash and the existing test simulates it via close(), a second connection in a live process, or an exception in a live repository, or when designing such a test. Covers the separate-process writer killed only after a confirmed commit, confirming the kill, read-back in a fresh process, rebuilding the object graph over real files for resumable operations, and why JDBC-versus-ORM equivalence must be proven, not assumed.
---

# Simulating a process crash, not a graceful close

A durability requirement says the store must survive a process crashing mid-operation. The tempting way to test it: write, then close(), then open a fresh instance and read. That proves survival of a graceful close, not a crash. close() is the normal shutdown path - it flushes buffers, finalizes the journal and releases locks, exactly the code path a crash bypasses. A crash means the process dies with buffers unflushed and no shutdown path run.

Two substitutes are especially common, and both miss the point:

- close() instead of a kill. A test "write, close(), new instance, read" demonstrates "survives graceful close", which the store does by design and proves nothing about crash durability.
- A second connection in a live process. A second connection shows the commit is visible to another connection in the same healthy process; no process died, so no crash was survived.

## The recipe

1. The writer is a separate process. A separate JVM (for example sqlite-jdbc directly, not through the ORM layer or Robolectric) increments a counter, commits the transaction, and signals "commit finished" (a marker file or a line on stdout) before holding the connection open and waiting. Success criterion: the test waits for that signal before killing anything - otherwise it can kill the writer before the commit and present a pre-commit kill as a crash.
2. Kill without a graceful close. The test terminates the writer with destroyForcibly(). Which signal that maps to (SIGKILL and exit code 137 on some JVMs) is platform-dependent; confirm by the actual exit code and process state rather than asserting 137 by default. close() is never called.
3. Confirm the death. Check the process actually ended (exit code, !isAlive()), not merely that termination was requested.
4. Read back in a fresh process. A new instance in a new process opens the store and reads the counter; the expected value is what was committed before the crash.

Pin the journal mode explicitly - setJournalMode(WRITE_AHEAD_LOGGING) and assert PRAGMA journal_mode == wal - so the durability guarantee under test is a stated fact, not a default you hope for.

## What not to do

- Do not present close() as a crash.
- Do not present a second connection as a crash.
- Do not present a throw hook or flow cancellation inside one live object graph as a process death.
- Do not conflate a process crash with a power loss - they are different failures with different guarantees.
- Do not assume JDBC and the ORM are equivalent. If the writer uses raw JDBC while the app uses an ORM over the same store (for example Room over SQLite), verify that the writer produces the same schema, SQL and journal mode the ORM produces - otherwise the test proves durability of a hand-written JDBC layer, not of the app's own store.

## Completion

- the writer signalled "commit finished" before the kill, and the test waited for it
- the process was ended with destroyForcibly() while the connection was still open, and the end confirmed by the actual exit code, not an assumed 137
- a fresh instance in a new process reads the committed counter
- the close()-based test is named "graceful close", not "crash"
- the boundary is stated honestly: what is proven is durability of a JDBC writer with schema/SQL/journal mode equivalent to the ORM's, not a crash of the Android app process itself

## Files outside a Room transaction

When a transaction replaces rows and the files they point to, delete the old files only after the
outermost transaction commits. An inner `withTransaction` finishes before the outer one; deleting at its end makes
rollback restore rows that point to deleted files. Run after-commit callbacks after the outer COMMIT, and protect the
commit-and-callback step from cancellation.

## Judge atomicity by row counts, not by the screen

After a kill in the middle of a bulk replacement, count rows in the app database tables (read-only `SELECT count(*)` as
root on a debug/emulator build) before and after. A list on screen after restart may not be scrolled to the top, and
it is easy to "see" a mixed state that is not there.

## An exception in a live object graph is not a process death either

A third substitute: stopping a resumable background operation by throwing from a
test hook inside the live repository object, or by cancelling its flow. The in-memory database, the fake settings and the
caches all survive the "break", so the test proves nothing about a real kill. It hides, for example, that a state
written by two separate commits can be left half-changed.

Build the fixture over files instead: a file-backed database and the real settings implementation in a temporary
directory. The "break" is: close the database, drop every reference and build **new** objects over the same files.

After each rebuild check the state on disk, not the screen: values that must change together changed together, the data is
readable before any recovery runs, and a repeat of the operation finishes the work without doing any item twice. It helps
when the progress mark is stored with the data itself, in the same transaction, so that a lost journal entry does not
corrupt anything.

This is still weaker than killing a process: closing the database flushes it. Use the rebuild for logic between phases
and the separate-process kill for durability.

## The success of the first write is not the success of the operation

When one confirmation to the user depends on two independent writes, trace the path from the confirmation back to the
durable write in each store. Check both failure channels: an exception and a returned result. Typical signs of a false
success are an ignored result of `runCatching` or `commit()` and an unconditional confirmation after the second step.

Test the paths separately: success, exception, returned error, and an interruption between the writes. In each case
compare the reported outcome with both stores after they are reopened without the old cache. Do not call a failure of the
second write a rollback of the first unless the rollback ran and its result was checked.

## Stage every phase boundary

One failure "somewhere in the middle" does not prove recovery from every phase. For each phase build the boundary state
at the storage level with the real data-access code: for example, some orders already marked as shipped, some not. First verify the boundary
itself, then invoke the resume and check the result. A state that the product writes in one transaction must be staged in
one transaction in the test as well; otherwise the test checks a state that can never occur.

## Deterministic write failure for rollback testing

To prove a destructive action rolls back cleanly, inject the failure at the write boundary instead of hoping for a natural crash: on a disposable device or emulator, restrict writes through the debug bridge's run-as access right before the irreversible confirm step, attempt the action, then restore permissions and compare the data before and after. `run-as` works only for debuggable builds; for others use an emulator image with root.

Read-only files alone do not guarantee the failure: deleting or replacing a file depends on the parent directory's write permission, not the file's. So deny the operation at the level the action actually uses - remove write permission from the store's directory when the action replaces files, and from the files when it writes in place - and then prove the denial landed: after the attempt, confirm the intended write was actually rejected (the store is byte-identical, or the tool reported the write failure for the target path), not merely that some error appeared. A denial that never reached the intended write is not evidence of rollback, and a silent success means the setup failed, not that rollback worked. The comparison - not the error message - is the evidence that rollback preserved the data.

## A damaged buffer: valid JSON with a broken field name

A truncated JSON file is not enough: the parser rejects it, and the schema check that should run before any side effect
stays untested. Use a buffer that stays valid but breaks the data: in a temporary copy change one letter in the name of a
required field. Then check that the item is neither lost nor counted twice after the next two runs, that the read
position did not move past it, and that a field of the wrong type does not block the queue forever. The positive control
is the same buffer without the change. This tests the reaction to damage; it does not prove that a killed process damages
files in this way.
