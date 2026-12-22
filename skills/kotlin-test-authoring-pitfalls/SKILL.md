---
name: kotlin-test-authoring-pitfalls
description: "Kotlin JVM and Android test authoring failures: backtick test names rejected by the compiler, six heterogeneous flows losing typed combine arguments, replay-free SharedFlow events emitted before subscription, mutation controls depending on the button being changed, late responses surviving Job.cancel, and stale-response regressions that pass because the stale data did not differ, runBlocking deadlocks on the Robolectric main thread, and hung tests that look like long ones."
---

# Kotlin tests that fail before they test the behavior

Separate compilation and harness setup failures from behavioral failures. A test that never subscribes or cannot compile does not demonstrate a product regression.

## Backticks do not make every JVM method name legal

Use descriptive words inside backtick test names, without colons or semicolons:

```kotlin
@Test
fun `empty input leaves state unchanged`() {
    // Exercise and assert the intended branch.
}
```

Backticks permit spaces, but the JVM backend still imposes identifier restrictions. A name rejected by the compiler is a compilation failure, not a red behavioral assertion. Rename it and rerun before interpreting the test result.

## A sixth heterogeneous flow changes combine overload selection

The familiar typed kotlinx.coroutines combine overloads accept up to five independently typed flows. Passing six does not simply add a sixth typed lambda parameter. Iterable or vararg overloads have a different shape and may erase the distinctions the transform relies on. Inspect the dependency version and selected overload rather than assuming combine is limited to five flows in total.

For six heterogeneous inputs, group two deliberately:

```kotlin
val finalPair = combine(fifthFlow, sixthFlow) { fifth, sixth ->
    fifth to sixth
}
val result = combine(firstFlow, secondFlow, thirdFlow, fourthFlow, finalPair) {
        first, second, third, fourth, pair ->
    buildState(first, second, third, fourth, pair.first, pair.second)
}
```

Here buildState and the flow variables stand for application-specific code. A named data class can replace Pair if ownership becomes unclear. Grouping preserves types without an array of unchecked casts. Verify the emissions needed by the test: every source must have emitted before combine can produce the first result. Do not assert an atomic snapshot across independent emissions unless the production design provides one.

## Start the SharedFlow subscriber before emitting

With replay = 0, an event emitted with no subscriber is not retained for a future subscriber. Calling launch does not necessarily execute its collect block before the next test statement. Extra buffer capacity does not turn it into replay for absent subscribers.

In a Robolectric harness where collection is queued on the Android main Looper:

```kotlin
val received = mutableListOf<Event>()
val job = scope.launch { events.collect { received += it } }
shadowOf(Looper.getMainLooper()).idle()
// Confirm subscription where the exposed flow API permits it.
triggerEvent()
shadowOf(Looper.getMainLooper()).idle()
// Assert the expected received event, then cancel job during cleanup.
```

This is a harness-specific ordering pattern, not a universal guarantee. If collection runs on a coroutine test dispatcher, drive that scheduler instead. Prefer an observable subscription barrier, such as subscriptionCount on an exposed MutableSharedFlow, when practical. Assert the received event, not merely that emit returned.

Do not add replay to production solely to make the test pass: that changes delivery semantics for later subscribers. For other Android harness boundaries, consult [Robolectric test boundaries](../robolectric-test-boundaries/SKILL.md).

## A mutation control must survive the changed UI path

A control for unrelated input must not press the very button a mutant hides. Otherwise both the regression test and its supposed control fail because they depend on the changed element. Reach the control verdict through an independent path and show that it remains green under the same mutant.

The target assertion must go red for the intended behavior, while the independent control stays green. A compilation error is neither result. For restoring files and attributing red evidence, consult [mutation control for regression tests](../mutation-control-for-regression-tests/SKILL.md).

## Job.cancel does not stop a late response

Cancelling a coroutine does not stop a blocking call already running on the IO dispatcher; its result can still be
written after the user started another request, for example a new search. Capture a request generation before
dispatching to IO and check it under the same lock that writes state. A reset and the late write must share one
cancellation barrier.

## A stale-response test must make the stale data differ

A regression for "the late response must not be applied" passes with the protection broken when the second request
returns the same values as the first. Make the two responses differ on purpose before releasing the delayed one, wait
for confirmed IO completion instead of a fixed sleep, and compare the whole resulting state, not one field.

## Do not end a late-result test on the flag the fix clears

If clearing `busy` (or any "done" flag) is itself part of the fix, a test that waits for `busy == false` can finish
before the late result is published and pass against the broken code. Hold the specific job or a barrier, release it,
and wait for that job to complete before asserting.

## Capture the shown value in the UI callback

An action passed from a list row must capture the row's value when the row is drawn, not look it up by index in the
ViewModel when invoked. Negative control: keep the old callback, update the ViewModel state, invoke the old callback,
and assert the action applied to the value the user saw.

## Completion

- Test sources compile with legal names and intentional combine overloads.
- The collector is subscribed before the event, and receipt is asserted.
- The target test fails under a behavioral mutation; the independent control passes.
- The restored code passes the intended suite, with compilation failures reported separately.

## `/*` inside a KDoc opens a nested comment

Kotlin block comments nest. A KDoc that mentions a glob such as `res/*` contains `/*`, which opens a nested comment; the final `*/` then closes only the inner one and the file stops compiling with an unrelated-looking error far below. A glob such as `values*/` is the opposite trap: its `*/` closes the KDoc early. Backticks do not help; describe such paths in words or break the pair with a space (`values* /`).

## Expression-body test that ends in assertFails is silently not run

`@Test fun x() = assertFailsWith<E> { ... }` returns `E`, not `Unit`. JUnit Jupiter ignores non-void test methods
(older versions without any warning): the build is green, `skipped=0`, the test simply is not in the XML report. Use a block body `{ ... }` or
`: Unit =`. To audit: compare `@Test` names in the source with `testcase` names in the XML, or check return types
with `javap` on the compiled test class.

JUnit 4 is stricter about the same mistake. When the last expression is `runBlocking` whose body ends in `assertIs`, `assertNotNull`
or another assertion that returns the checked value, the generated test method is non-void and the class fails with
`InvalidTestClassError` before its tests run. Use a block body or make the declaration explicitly return `Unit`, then
confirm the XML contains the expected testcase rather than trusting a green compilation.

## A broad assertFails hides the state it was meant to protect

A negative test such as `assertFails { load(bad) }` can stay green after the early validation is disabled: a later step
throws anyway, but the wrong state has already been accepted. Assert what must not change as a separate statement
after the exception, such as the stored version or another trusted value. Mutate the early check to prove it:
only the state assertion goes red.

## `= runBlocking { }` returns the last expression

A JUnit 4 test written as `fun t() = runBlocking { ...; assertNotNull(x) }` returns whatever the last call returns
(for example a `String`), not `Unit`. JUnit rejects the whole class with `InvalidTestClassError` before any test
runs. Declare `: Unit` or use a block body.

## Red run without deleting the fix

Use two freshly created copies of the checkout: one with the reviewed code, one with the old code and
the same new tests. Verify the code bytes and that the test set is identical before running it. Never overwrite
working files in the checkout you are reviewing: restoring from the index would lose unstaged changes. For several tests, one targeted run per copy is enough when each failure can still
be attributed to the intended old behaviour.

## A deadlock test must fail, not hang

- If one side of the deadlock runs under `NonCancellable` (for example Room `withTransaction` wrapped in
  `withContext(NonCancellable)`), a `withTimeout` around it never fires and the run hangs. Start that side in its own
  scope with `async`, wait with `withTimeoutOrNull { it.await() }`, and on timeout cancel the *other*, cancellable
  side: it releases its lock, the first side finishes, and the test fails with a message.
- Make the race deterministic: wait (with a time cap) until the other side actually holds the lock before starting
  the second one. A private `Mutex` can be read by reflection: `getDeclaredField("lock")` -> `isLocked`.
- Prove it with the old lock order restored: the test must go red within its cap, twice.
- "Only one at a time" (single-flight) without a hang: hold the first call inside a fake transport on a
  `CountDownLatch` with a cap, poll (with a cap) until the second thread is `WAITING`/`TIMED_WAITING` or finished,
  then release; daemon threads and `join` with a cap. The "no lock" mutant then fails on the request count instead
  of hanging.

## Do not edit code while a background Gradle run is compiling

A run started mid-edit can compile main sources from the old text and test sources from the new one: the tests fail
with "Unresolved reference" to a method that was just added. Finish all edits, then start the run; while it runs in
the background, leave the sources alone.

## A new function-typed parameter must not go last

A trailing lambda `Foo(a, b) { ... }` binds to the last parameter. Adding a new parameter of function type with a
default at the end of a constructor or function silently rebinds every existing trailing-lambda call to it: the
code compiles and the old callback is never called. Put the new parameter before the existing last one, or grep the
call sites for trailing lambdas first.

## Deterministic interleaving of two suspend operations

To test a race between two suspend operations without `sleep`, give each side (and the expensive computation) its
own manual dispatcher: a queue of `Runnable` with a `runOne()` step. Build Room with `setQueryExecutor { it.run() }`
and `setTransactionExecutor { it.run() }` so DAO calls do not escape to a real pool. The interleaving is then the
order of `runOne()` calls, and the test is stable.

## Exceptions through runBlocking are copies

With assertions enabled, `runBlocking` may rethrow a copy of the exception with a recovered stack trace. In tests of
cancellation or failure propagation compare type and message, not `assertSame`. Across plain `Thread` +
`runCatching` the identity holds.

## kotlinx Mutex is not reentrant

`kotlinx.coroutines.sync.Mutex` is not reentrant: a public function takes the lock, and the inner steps it calls
must not take it again, or they wait forever with no error. Keep one lock-taking entry point per operation and
plain internal helpers under it.

## Reflection by parameter count breaks silently on a new parameter

A test that builds an object with `constructors.single { it.parameterCount == N }` fails with
`NoSuchElementException` as soon as the constructor gets one more parameter, and "check only the touched modules"
does not see it when the test lives in another module. Call the constructor directly or look it up by parameter
types. When changing a widely used constructor, grep `parameterCount ==` across all modules and run their tests.

If the test module cannot even name some parameter types (a default value whose type lives in a module the test
has no compile dependency on: "Cannot access class ..."), use the synthetic defaults constructor: in
`declaredConstructors` take the one whose last parameter is `kotlin.jvm.internal.DefaultConstructorMarker` with an
`int` mask before it, place the values you have by `parameterTypes[i].isInstance(value)`, and for every other slot
pass null and set bit `1 shl i` in the mask. New parameters with defaults then do not break the test.

## A Gradle `--tests` filter that matches nothing can still pass

`--tests '*ExampleMessageTest'` does not match `ExampleMessageEnTest`. Gradle normally fails with "No tests found for
given includes", but with `failOnNoMatchingTests = false`, or on some test tasks, it reports BUILD SUCCESSFUL with no
tests run. Filter by the common part (`*ExampleMessage*`) and confirm the run in the
XML reports (number of test cases), not by the exit code. Before a full check round, run detekt of the touched
modules alone: focused test runs do not catch line length or ReturnCount in new code.

## runBlocking on the Robolectric main thread can deadlock with a ViewModel

A test on the Robolectric main thread calls `runBlocking { repo.op() }`, and `op` takes a `Mutex`. A coroutine in
`viewModelScope` still holds that mutex and resumes on the main dispatcher after a Room call. The main thread is parked
in `runBlocking`, so the coroutine never resumes and the mutex is never released. Nothing fails and nothing times out.

Polling for a visible effect does not protect against this: a row written inside the locked section can appear before
the lock is released. Run such a call on another thread and keep pumping the main looper until it finishes:

```kotlin
val worker = Executors.newSingleThreadExecutor()
try {
    val result = worker.submit(Callable { runBlocking { repo.op() } })
    until { result.isDone } // loop with ShadowLooper.idleMainLooper and a deadline
    return result.get()
} finally {
    worker.shutdownNow()
}
```

Diagnose with `jstack` on the `Gradle Test Executor` process: the `Test worker` thread parked in
`Sandbox.runOnMainThread` and an `SDK nn Main Thread` parked in `BlockingCoroutine.joinBlocking` at a test line name
the test exactly.

## A hung test looks like a long test

Gradle's default for a `Test` task is no time limit. One hung test can keep a full check busy for hours while
other tasks have already finished, and the log still looks like work in progress. Before reporting a check as running,
compare the log's modification time with the clock and look at the load on the build machine. A stale log with an
idle machine means hung.

Set `timeout` on all `Test` tasks and make it overridable, so the limit can be proven quickly:

```kotlin
tasks.withType<Test>().configureEach {
    timeout.set(Duration.ofMinutes(providers.gradleProperty("testTimeoutMinutes").orElse("30").get().toLong()))
}
```

Prove it on the old hanging test with a limit of one minute: the task must fail with `Timeout has been exceeded`. Also
reproduce the hang several times before the fix and repeat the fixed test with `--rerun`, because a race that hangs
once may pass by luck.

## A "wait" that spins CPU is an already-completed signal

A hung test that loads a core at 100% is not waiting — it is looping. An idle parked thread means a real wait;
a spinning thread means the wait condition is already true and the loop never exits. `jstack <pid>` on the test
worker shows the exact frame of the wait loop, and `ps` shows the CPU share; together they diagnose this in
minutes instead of a timeout guess.

One cause is overload selection: `CompletableDeferred(Unit)` does not create an empty deferred. Next to
`CompletableDeferred(Job?)` there is a `CompletableDeferred(T)` overload, and passing a value selects the
"already completed with this value" variant. `await()` then returns immediately, and a gate built on it spins
forever. The unfinished signal needs the explicit type argument: `CompletableDeferred<Unit>()`. Verify which
overloads exist in the dependency version at hand with
`javap -cp <coroutines-core-jvm.jar> kotlinx.coroutines.CompletableDeferredKt` — do not assume the signature
from memory.

Design the wait with explicit states (ready / waiting for the signal) and await only in the waiting branch,
instead of overloading null to mean "ready" across branches; the explicit state also removes the need for
non-null assertions that static analysis flags.

## A live-network test on a host that a server firewall rejects

A live test can time out on one build host while the same request succeeds from another, with outbound traffic open on
both. Compare from both hosts before touching the code: a server-side allow list is an environment fact, not a defect.
Skip the test on that host through its existing switch, and keep the run on an allowed host as a required separate
step, because the skip otherwise removes the only live coverage.

## Do not replace Dispatchers.Default with Unconfined to fix InjectDispatcher

A test that fails with an InjectDispatcher detekt warning because production code reads `Dispatchers.Default` directly
cannot be fixed by replacing `Dispatchers.Default` with `Dispatchers.Unconfined` in the production code. `Unconfined`
does not preserve the serialization and ordering guarantees of `Default`: coroutines start eagerly on the calling
thread until the first suspension, and mutex-based serialization tests can
pass for the wrong reason - the test weakens the very checks it is meant to enforce.

Inject the dispatcher through the constructor instead:

```kotlin
class Repository(
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.Default
) {
    suspend fun operation() = withContext(ioDispatcher) { /* ... */ }
}
```

In the test, pass `Dispatchers.Unconfined` (or a `TestDispatcher`) only to the constructor, leaving production code
on `Dispatchers.Default`. If the production code must remain on `Default` for serialization, an
`Executor-as-CoroutineDispatcher` bridge can supply a controlled executor without changing the production dispatcher
reference.

The trap is recognizable when a detekt fix changes test behavior: tests that previously caught ordering violations
start passing, but the violations were real. Restore the original dispatcher reference and inject through the
constructor.

## `runCatching {}.getOrNull()` swallows cancellation

In portable scenario code, wrapping I/O in `runCatching { ... }.getOrNull()` turns cancellation into an empty
result: the cancelled coroutine keeps decoding and writing state after the screen closes. Some methods rethrow
CancellationException, neighbours do not - the behaviour is inconsistent.

Keep the Result and rethrow cancellation explicitly:

```kotlin
val r = runCatching { ... }
r.exceptionOrNull()?.takeIf { it is CancellationException }?.let { throw it }
```

Ordinary errors stay an empty result; cancellation always reaches the caller. Recognition: `runCatching` next to
`withContext`/I/O in scenario code; check whether neighbouring methods rethrow CancellationException. Regression
control: a test in the common module with a stub storage that throws CancellationException - red before the fix,
green after (a negative control of the new test).

## A synchronous read needs cooperative cancellation checks

A synchronous byte read (`readAllBytes()` and similar) does not observe cancellation: the coroutine can be cancelled
mid-read, the read returns bytes normally, and a heavy decoder starts after cancellation. Rethrowing
CancellationException from runCatching does not help - there was no exception. `withContext` discards the result of
cancelled work; it does not stop work already running.

- Check `currentCoroutineContext().ensureActive()` after the read and before entering the decoder, and before
  processing the next queue element (after cancellation the rest are neither read nor decoded).
- Recognition: synchronous `read`/`decode`/`copyTo` without suspension points inside `withContext`.
- Regression control: the byte source cancels the real Job on the first read, the decoder counts calls - after
  cancellation there must be zero calls (red before the fix).

## An unimported `Record` resolves to java.lang.Record

In a Kotlin/JVM file (including commonTest of a KMP module with a jvm target) an unimported name `Record` resolves to
`java.lang.Record` (JDK 14+), not to the project's model class: java.lang.* is imported automatically. An anonymous
object delegating a store (`object : CatalogStore by base { override suspend fun get(id: String): Record? ... }`)
fails compilation with "Return type of 'get' is not a subtype of the return type of the overridden member" /
"expected 'java.lang.Record?', actual '<model package>.Record?'". The error points at the override line; the cause
is a missing import in the file.

Import the model Record explicitly; check `grep -n "^import .*Record$" <file>` before writing store wrappers in
tests. A green metadata compilation does not catch this: a JS target has no such resolution, the error appears only
on jvm compilation.

## runCurrent does not wait for a real dispatcher

In a contract test (jvmTest, runTest) of a scenario whose path does `withContext(Dispatchers.Default)` inside
`scope.launch` and calls a platform port, `runCurrent()` after the call waits for nothing: the work sits on a real
thread outside the test scheduler, and an assertion on state reads a stale value or flakes. `runCurrent` /
`advanceUntilIdle` only see the test scheduler.

Bind the assertion to the completion event, not to a scheduler quantum: collect the scenario's StateFlow with
`val s = model.state.first { (it as? ExampleState)?.item != null }` and assert on that value (both the success branch
and the port-failure branch). A background child coroutine of the TestScope finishes when the scheduler is pumped;
the "state never updated" regression is caught by runTest's own timeout, not by a false green.

Recognition: `withContext(Dispatchers.IO/Default)` or another external dispatcher inside launch in the code under
test, and the test reads `state.value` right after the call; signs are suspiciously instant passes or CI flakiness.
Negative control before the final run: distort the production code (swap the outcome, permanent failure in the
success branch, disabled save check) - exactly the targeted new tests must fail, the rest stay green.
