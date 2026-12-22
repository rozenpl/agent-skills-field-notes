---
name: gradle-tests-filter-wipes-reports
description: "Targeted Gradle --tests runs replacing accepted Test task reports; preserving evidence and counting Android debug/release executions separately from unique tests."
---

# Targeted Gradle tests replace task reports

Observed behavior: a targeted Test task run replaces reports for that task, not just the selected class. Treat its output directory as mutable, not an accumulating evidence archive. The cleanup mechanics were not verified against Gradle source; this is an observed failure mode, not a guarantee for every version or custom reporting setup.

## Preserve accepted evidence before another run

1. Name the exact Test task and its report directories. Typical locations are build/test-results/<task> and build/reports/tests/<task>, but inspect configured outputs rather than assuming defaults.
2. Copy accepted XML and HTML reports to a separate evidence directory before a targeted run or clean. Record the source revision, producing command, log, and exit status beside them.
3. Confirm the archive contains the expected files before invoking --tests.
4. Keep the new run's output separate from the archived accepted run.

Why: --tests selects execution; it is not a request to preserve unselected classes' old reports. A module can have test, testDebugUnitTest, and testReleaseUnitTest tasks with independent outputs. Report scope follows the task, not an informal module-wide notion of tests.

A subsequent full test run generates new evidence on its own revision. It does not restore the deleted historical evidence. Say “new full run,” not “old report restored.”

## Count Android variants honestly

- Group XML by concrete Test task and report directory before counting. Report tests, failures, errors, and skipped from each root testsuite. Do not count both a parent aggregate and its child suites if the producer uses nested suites.
- Distinguish executions from unique test identities. The same class and test name can run in both debug and release. Two executions do not mean two distinct tests or doubled coverage.
- Compare testcase class/name identities across variants, preserving parameterized names. State the identity rule and retain the per-variant totals; merging identities must not conceal a variant-specific failure.
- For a claimed complete green run, require one full invocation on the final source tree, with revision, working-tree state, command, time, exit 0, and its primary XML. Name the required tasks and variants explicitly. Mixed files from earlier partial runs cannot establish completion.
- UP-TO-DATE output does not prove fresh execution. When fresh execution is required, deliberately rerun the required tasks (for example, with --rerun-tasks), after preserving accepted evidence. Distinguish newly executed tests from reused outputs in the report.
- An overall BUILD FAILED followed by a green rerun of one module is not a complete green run. Perform a new full invocation for that claim; do not combine the failed run's XML with the selected retry. Keep output provenance separate even when individual test counts look correct.

## A filter binds to the task before it

In `gradle :a:testDebugUnitTest :b:test --tests '*Foo'` the `--tests` filter applies only to `:b:test`; `:a:testDebugUnitTest` runs its whole suite. For a short control run put a filter right after each task, or run the tasks separately.

## Count from one finished run

`cp -r results/ dest/` into an existing `dest/` creates `dest/results/` and leaves the previous XML on top, so a count silently reads the old run. Copy each attempt into a new directory and count only XML from one completed run.

## Recount skipped tests from the primary XML

A report wrapper can undercount skipped tests: the primary XML of the run declares attributes tests and skipped on each testsuite, and the executed count is tests minus skipped, not the declared tests number. Sum the attributes with a structural parser over the testsuite elements - not by quoting an earlier summary - and state both numbers. A count copied from a previous summary is not evidence: recheck it against the primary XML of the exact run you cite, and correct earlier notes that repeated the wrong total. "Failures and errors are zero" with skipped folded into the total is not a complete green run.

## Completion

Accepted evidence remains readable outside mutable build outputs. The summary names each task directory and separates variant executions from unique tests. Any claim of full-suite success has a single completed run, source revision, and exit status behind it.

## Android module: `:mod:test` has no `test` results folder

In an Android library or app module `gradle :mod:test` runs `testDebugUnitTest` and `testReleaseUnitTest`; results
land in `build/test-results/testDebugUnitTest` and `.../testReleaseUnitTest`, there is no `build/test-results/test`.
A counter that looks only at `test/` reports a false "0 tests". Pure JVM modules (`kotlin("jvm")`) do use `test/`.

## An Android library `:mod:test` is an aggregate task, not a Test task

On a `com.android.library` module, `:mod:test` is an aggregate of type `Task` without the `--tests` option:
`gradle :mod:test --tests '*Foo'` is rejected before any test runs. Put the class filter on the concrete Test tasks
(`:mod:testDebugUnitTest --tests '*Foo'`, and `testReleaseUnitTest` when needed). Before relying on a filter command,
check `gradle help --task :mod:test`: if the printed Type is not `org.gradle.api.tasks.testing.Test`, the `--tests`
form will not pass. For the same reason an exit 0 of the aggregate is not proof: read the XML under
`test-results/testDebugUnitTest/TEST-*.xml` (tests/failures counts) as the run's evidence.

## Read the failure text: wrong task kind, or wrong task name

The two failures look similar and lead to different fixes:

- `Problem configuring task <path> from command line. > Unknown command-line option --tests` - the task exists, but it is
  not a `Test` task (an aggregate over the variants). Put the filter on the concrete test tasks instead.
- `Task '<name>' not found in project ...` - the module or the variant name is wrong. Check the module list and the
  variant names before changing the filter.

Neither is a project problem, and neither is evidence that the tests did not run: in both cases no test executed.

## `--rerun` at the end of a task list does not rerun the whole list

In [Gradle 7.6 and later](https://docs.gradle.org/current/userguide/command_line_interface.html)
`--rerun` is an option of the task it follows, while `--rerun-tasks` applies to the whole graph.
`gradle :t1 :t2 :t3 --rerun --continue` forces only `:t3`; the others may stay `UP-TO-DATE`. Put `--rerun` after every
task that must run, or run each one with its own `gradle :t --rerun`. Then check the outcome and the fresh report of
each task: a non-zero number of executed tests, or a real analysis report. The summary line `1 executed` does not
confirm that the other tasks ran.

## Point rerun of one task instead of a full forced run

FROM-CACHE and UP-TO-DATE on a required test task mean the tests did not execute in this run; a green exit and
`N actionable tasks: M executed` do not count cached results as executed. When the criterion demands fresh executed
tests, a full `--rerun-tasks` is wasteful: rerun only the touched task.

- `gradle :module:testTask --rerun` (Gradle 7.6+) forces exactly that task; the rest of the graph
  stays cached - seconds instead of minutes. This is not `--no-build-cache` (the cache can still serve results).
- Prove execution from the fresh primary XML: tests/failures/errors/skipped per testsuite, executed = tests −
  skipped, non-zero count, and the newest report mtime inside the run window. Record the revision, command, start and
  end time, exit code, task outcomes and XML sums in the run report.
- The same point rerun proves that a Kotlin Multiplatform metadata compilation really ran; FROM-CACHE and SKIPPED
  confirm nothing.
- A good order is touched modules first, then the full command as an ordinary run. The final run is green with those
  tasks UP-TO-DATE, which does not contradict the separately recorded fresh executions.
- Negative controls of new tests stay separate: a compilable mutation of production code, a `--tests` selection of
  one class, exactly the targeted test fails while neighbours stay green, then the mutation is removed and the
  production diff is empty (see
  [mutation-control-for-regression-tests](../mutation-control-for-regression-tests/SKILL.md)).
