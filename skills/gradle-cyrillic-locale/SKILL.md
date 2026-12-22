---
name: gradle-cyrillic-locale
description: "A Gradle test/compileDebugUnitTestKotlin run in a Kotlin project fails with InvalidPathException: Malformed input on a path containing Cyrillic characters, produced by a backtick-named test function, when the container locale is POSIX/C (sun.jnu.encoding=ANSI_X3.4-1968). Use on an encoding error in a class path; first match the error text and the JVM encoding."
---

# Kotlin tests with Cyrillic in the class path: set the locale to C.utf8

## The answer

`InvalidPathException: Malformed input` on a Cyrillic name in the class path means the JVM is not reading paths as UTF-8 (`sun.jnu.encoding=ANSI_X3.4-1968` under a `POSIX`/`C` locale). Fix by setting the locale `C.utf8` before `gradle`, not by renaming the tests.

## Why

The Gradle daemon inherits the locale from its starting environment. Under `POSIX`/`C` the JVM reports `sun.jnu.encoding=ANSI_X3.4-1968` and fails to encode the Cyrillic characters that backtick test names put into the class path. Renaming the tests "fixes" a symptom that is not the fault: Cyrillic backtick names are legal; they are not the error.

## Steps

1. **Match the error text.** The message contains a class path with Cyrillic, going back to a test function name. If the path has no Cyrillic, the cause is different and this skill is not about it.

2. **Match the JVM encoding.** `java -XshowSettings:properties -version` - find `sun.jnu.encoding`. This checks the JVM itself, not the Gradle daemon: a separate `java` run does not check the daemon.

3. **Set the locale and restart the daemon.** `export LANG=C.utf8 && export LC_ALL=C.utf8`, then `gradle --stop` and a new `gradle`. The daemon keeps the environment it started with; without `--stop` the old locale does not change. Criterion: the run itself passes - only it confirms the daemon saw the new locale. With a shared `GRADLE_USER_HOME` and parallel work copies, `gradle --stop` kills the other copies' daemons of the same Gradle too: use a one-off daemon (`--no-daemon`) instead, and check whose daemon it is via `/proc/PID/cwd`.

4. **Do not rename the tests.** Cyrillic backtick names are legal; they are not the error.

## Completion

- `sun.jnu.encoding` is UTF-8 under the new locale;
- the run passes after the locale change and daemon restart;
- the code was not changed.
