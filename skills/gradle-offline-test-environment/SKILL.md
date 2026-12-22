---
name: gradle-offline-test-environment
description: "Prepare a reproducible Gradle test run from wrapper and build configuration; diagnose missing signing keys before tests, offline No cached version and plugin-not-found failures on a fresh copy, missing SDK tools, Python child interpreters, and container resource limits."
---

# Prepare an offline Gradle test environment

A successful incremental build does not establish that the cache can support clean tasks, a new test runtime classpath, or a platform-specific native tool such as protoc. Each can request artifacts the earlier build never resolved.

## Establish the actual tools

Read `gradle/wrapper/gradle-wrapper.properties`, the relevant `build.gradle` or `build.gradle.kts` files, and `gradle.properties` before choosing tools. Derive the Gradle version, SDK requirements, signing contract, and build flags from this checkout, not remembered settings. Discover the available JDK, Gradle, Android SDK, and Gradle cache. Run the selected tools' version commands and record their versions and selected locations. A configured path is not evidence that its executable runs.

Set JAVA_HOME and the Android SDK variables required by the build (ANDROID_HOME and, where required, ANDROID_SDK_ROOT). Keep them consistent. Supply sdk.dir in local.properties if required, preserving other existing properties. Treat local.properties as machine-local, not portable project configuration.

Prefer the checked-in wrapper. If it is absent, report that fact and use an available compatible Gradle only after checking the project's version requirements. A wrapper script alone also does not prove its Gradle distribution is cached.

## Missing signing key before tests is an environment failure

If Gradle exits with status 1 before tests start and the log names a missing debug signing key, inspect the relevant signingConfigs block and the property it actually reads. Supply an already authorized key location through that supported property, for example `-Pexample.debugKeystore=<authorized-key-file>` only if the build defines that property. The property name is illustrative, not a Gradle standard.

Do not create, copy, or print key material merely to make the run pass. If no authorized key is available, report the missing signing input as a blocker. Signing may be required by a task dependency even when the intended check is a test.

Preserve the original log, then rerun the required task after correcting the input. Verify that it reaches the test report. Report a pre-test setup failure separately from a failing application assertion: exit status alone cannot distinguish them.

## Resolve cache gaps without misdiagnosing compilation

A populated cache on a long-lived worktree does not prove a **fresh copy** can resolve plugins offline. A `git archive` plus `git init` (or any new checkout on the build host) starts with JDK, SDK and signing inputs present and still fails `--offline` on a plugin the old tree had cached. Recognition: `FAILURE` with `Plugin was not found` / `could not resolve plugin artifact` under `--offline` on that new copy; the same task without `--offline` succeeds. That is a cache gap, not a broken source. Do not edit the project to "fix" the plugin.

1. Preserve the exact failing task and artifact coordinate from `No cached version ... available for offline mode` or from `Plugin was not found` / `could not resolve plugin artifact`.
2. Identify the resolution layer: build plugin, test classpath dependency, or platform-specific executable/classifier. Cached ordinary JARs do not establish that a native classifier is cached. Cached application dependencies do not establish that a plugin such as detekt is cached for a new copy.
3. Check whether the configured repository is reachable through permitted network access. Authentication, network policy, and repository outages are not source compilation defects.
4. If network access is allowed and available, rerun the required task without --offline, then repeat it with --offline. The offline repeat is the evidence that the required dependency set was populated. After the online run succeeds, leave the sources unchanged: the pass was cache fill, not a code fix.
5. If access is prohibited or unavailable, report the missing coordinate and blocker. Do not bypass policy or claim the source is broken.

## Match Python to the process Gradle launches

When a test invokes python3 and requires cryptography, installing it into an unrelated interpreter does nothing. Prepare a virtual environment with the needed package and put its bin directory first in the build's PATH. Verify both the interpreter selected by python3 and import cryptography under that same environment before rerunning Gradle.

Why: a Gradle child process inherits the build process environment, not necessarily the interactive shell in which a virtual environment was activated. Verify the launch context, not merely the existence of a venv directory.

## An env-gated probe came out skipped: keep the result, prove the cause separately

An `assumeTrue`-gated test can be skipped although the variables are set on the `gradle` command line and the build exits
0 with `BUILD SUCCESSFUL`. When the same command is re-run with `--no-daemon` and a forced execution of the test task
(`--rerun`, `--rerun-tasks`), the probe may execute: the primary XML then shows `tests=1 skipped=0 failures=0`.

- A skipped env-gated test is not a pass whatever the exit code. If the build does not declare the relevant
  environment value as a task input, changing it alone may not force execution. Confirm that this run executed the
  task, then check its fresh XML for the selected tests and their skip counts; a cached XML is not a new run.
- Such a re-run changes **two** conditions at once, so it does not establish why the probe was skipped. A client does pass
  environment variables to the daemon (Gradle, "Understanding the Daemon"), so "the daemon never sees my variables"
  is not a rule to write down. Other causes stay open: a daemon started with a different environment, a build that
  filters the environment of the test task, a variable not exported.
- To test whether daemon reuse affects the result, force the same test task to execute in both controls and change
  only daemon reuse: (a) use the live daemon and (b) use `--no-daemon`. Print the non-secret probe variable from
  inside each test JVM. A difference shows where to investigate; the fresh XML shows whether the test ran.
- Recognition: a probe skipped in the report although the variables were set in the command, and a green build with no
  executed test.

## Fit the current container

For EAGAIN, unable to create native thread, or daemon disappearance, use [gradle-eagain-jvm-tool-options](../gradle-eagain-jvm-tool-options/SKILL.md) to measure limits and attribute processes before changing JVM settings. There is no universal `org.gradle.jvmargs` remedy: a memory option does not resolve every PID or thread limit.

Inspect cgroup memory and PID limits and usage. Host free memory is not the container's available budget. Reduce --max-workers according to those limits and leave capacity for the daemon, test workers, compiler processes, and native tools. Do not carry an old worker count to a different container as if it were a requirement.

## Produce one complete run

For a multi-module survey, use the relevant test tasks with --continue so independent failures can be collected. Preserve the nonzero exit status; --continue is not permission to ignore failures.

After repairing the environment, perform one complete required run. If actual re-execution is needed, use --rerun-tasks rather than copying an abbreviated or unverified flag.

Before any targeted `--tests` rerun, use [gradle-tests-filter-wipes-reports](../gradle-tests-filter-wipes-reports/SKILL.md) to preserve existing reports. A filtered run can replace a whole Test task report directory, destroying the evidence of the earlier complete run.

A timeout is not a test verdict. The first `lint` plus `testDebugUnitTest` of an app with a large dependency tree can spend the whole outer limit on compiling and lint before any test finishes, and exit code 124 can also arrive when tests and detekt have already passed and only lint is still running. Do not call such a run failed by tests, and do not call it green either: keep the result of each finished task, then repeat the missing task on the warm build.

A client-side `timeout` around a remote build ends the client only. Gradle keeps running on the other machine and
keeps the machine busy until someone stops it, so "timed out" does not mean the machine is free. Stopping it is a separate
permitted action, not an automatic part of the limit: first establish the state of the original run and bind the stop
to its identity - the daemon or build invocation you started, by its confirmed identifier. A Gradle process can be
shared or already belong to other work. When the identity or the state is uncertain, only observe and report the
busy machine; do not stop an unattributed process.

Keep the command, selected tool versions, source revision, exit status, log, and primary XML together. A sum of XML files left by unrelated partial runs is not evidence of one green suite. Separate UP-TO-DATE or cache reuse from tests actually executed when the acceptance criterion requires fresh execution.
