# Agent skills: traps and checks from real work

Skills for AI coding agents, and for the engineers who run them: builds, tests, Git, shells and evidence. Each one is a short, self-contained note about a failure mode that took real effort to find: what it looks like, how to prove the cause, and what to do instead.

All examples are neutral: names are invented, domains are `example.org`, addresses come from the documentation ranges.

## How to use

Copy the folders you need into the directory your agent reads skills from. An agent chooses a skill by its `description`, so take only what matches your work. Read a skill before you install it, as you would any other instructions for an agent.

```
skills/
  <skill-name>/
    SKILL.md        # YAML front matter (name, description) and the body
    references/     # optional scripts and details
```

Tool behaviour changes between versions, so check a claim against the version you run.

## Contents (80 skills)

### Android and Compose

| Skill | Covers |
|---|---|
| [adb-timeout-retry](skills/adb-timeout-retry/) | Wrap adb calls in a timeout-and-retry layer so a single hung adb invocation does not crash the whole test scenario, and turn a second hang into a distinct, diagnosable failure |
| [android-adb-text-input](skills/android-adb-text-input/) | Type long text into an Android emulator field over adb and verify it reliably |
| [android-compose-screen-test-harness](skills/android-compose-screen-test-harness/) | JVM (Robolectric) tests of real Jetpack Compose screens with navigation, file pickers, Activity and configuration recreation and database writes, without Hilt testing artifacts |
| [android-consent-settings-migration](skills/android-consent-settings-migration/) | One-time migration of privacy or consent settings in an Android app on upgrade (for example turning analytics or crash reports off by default and requiring explicit opt-in) |
| [android-emulator-biometric-enrollment](skills/android-emulator-biometric-enrollment/) | Prepare an Android emulator for PIN and fingerprint tests when locksettings set-pin exits 255, enrollment remains on Set up Pixel Imprint, or a flow sees the lock screen |
| [android-emulator-mid-run-death-diagnosis](skills/android-emulator-mid-run-death-diagnosis/) | Diagnose why a QEMU Android emulator died in the middle of a run: tell a crash from an orderly external kill, find the killer among host locks and reapers, and prevent duplicate-launch kills caused by an empty AVD-name probe under load |
| [android-emulator-shutdown-durability](skills/android-emulator-shutdown-durability/) | Android emulator e2e persistence failures after adb emu kill; guest page-cache and SQLite WAL loss, sync-before-stop cleanup, and separating emulator shutdown from app process crashes |
| [android-flag-secure-ui-state](skills/android-flag-secure-ui-state/) | Android FLAG_SECURE switching at the wrong time inside a multi-step NavHost destination; UI-state-driven capture policy and Robolectric window-flag regression tests |
| [android-lint-detekt-baseline](skills/android-lint-detekt-baseline/) | Put Android Lint and detekt into an existing Android/Kotlin project as a failing check with a baseline, without silently widening suppressions or compiling the wrong variants |
| [android-localization-traps](skills/android-localization-traps/) | Traps when adding translations to an Android app and when switching the app language at runtime |
| [android-room-column-added-test-fallout](skills/android-room-column-added-test-fallout/) | Adding a column to a Room/SQLite table turns green tests red: pinned column sets, cross-version SELECT * copies, hard-coded schema version literals |
| [android-talkback-action-evidence](skills/android-talkback-action-evidence/) | Android TalkBack e2e evidence when coordinate taps skip a sheet or are mistaken for accessibility activation, when a criterion requires that TalkBack itself performed the action, or when a sheet item disappears from the tree at large font scale |
| [compose-custom-shadow-translucent](skills/compose-custom-shadow-translucent/) | Draw shadows and graphics-layer records in Jetpack Compose without crashes or see-through artifacts |
| [compose-forbidden-literal-scan](skills/compose-forbidden-literal-scan/) | Review forbidden Jetpack Compose color, dimension and animation literals in Kotlin files |
| [compose-plain-state-skipped-recomposition](skills/compose-plain-state-skipped-recomposition/) | A Jetpack Compose screen that does not redraw after a tap although the state holder changed: a checkbox stays unchecked, a button stays disabled, a selection does not appear, while unit tests of the state class are green |
| [compose-robolectric-window-pixels](skills/compose-robolectric-window-pixels/) | Compose captureToImage timing out under Robolectric NATIVE; window bitmap capture, boundsInWindow cropping, and ARGB conversion for bitmap generators |
| [compose-weight-internal-import](skills/compose-weight-internal-import/) | In Jetpack Compose an explicit `import androidx.compose.foundation.layout.weight` resolves to the internal symbol `RowColumnParentData` and breaks compilation with a misleading error about accessing someone else's internal API |
| [e2e-scenario-repair-cycle](skills/e2e-scenario-repair-cycle/) | Repairing a failing UI e2e scenario without a tap-run-ask loop |
| [keystore-getkey-null-not-exception](skills/keystore-getkey-null-not-exception/) | KeyStore.getKey returns null for a missing alias instead of throwing, on Android and on any JVM |
| [logcat-vm-freeze-triage](skills/logcat-vm-freeze-triage/) | Emulator flow hangs minutes / ANR / gRPC DEADLINE_EXCEEDED: use saved device-logcat kernel markers to prove a whole-guest-VM freeze before blaming app code, and record a scenario as failed with a proven external cause instead of rerunning it to green |
| [maestro-failed-step-diagnosis](skills/maestro-failed-step-diagnosis/) | Diagnose failing Android Maestro flows using commands.json, screenshots and hierarchy dumps |
| [robolectric-sdk-pinning](skills/robolectric-sdk-pinning/) | Fix Robolectric JVM tests that fail with an unsupported-SDK error when an Android module's targetSdk (or compileSdk) exceeds the maximum SDK the installed Robolectric version supports |
| [robolectric-test-boundaries](skills/robolectric-test-boundaries/) | Robolectric tests involving viewModelScope, Main.immediate, unavailable AndroidKeyStore, or WorkManager/Room native SQLite failures that occur only in the full module; choosing tests without false green results |

### Gradle, Kotlin and JVM

| Skill | Covers |
|---|---|
| [build-failure-research-without-runs](skills/build-failure-research-without-runs/) | Researching a flaky build-tool failure (compiler, lint, test runner) when no build run is allowed |
| [gitignore-unanchored-build-swallows-sources](skills/gitignore-unanchored-build-swallows-sources/) | A .gitignore pattern like 'build/' without a leading slash matches a directory named build at ANY depth, including a package segment inside source paths; git add then silently skips those files while git status stays clean |
| [gradle-cyrillic-locale](skills/gradle-cyrillic-locale/) | A Gradle test/compileDebugUnitTestKotlin run in a Kotlin project fails with InvalidPathException |
| [gradle-eagain-jvm-tool-options](skills/gradle-eagain-jvm-tool-options/) | A Gradle/JVM build in a container with a pids/memory limit fails with EAGAIN or "unable to create native thread", or "Gradle build daemon disappeared unexpectedly" |
| [gradle-lint-crash-daemon-log](skills/gradle-lint-crash-daemon-log/) | A Gradle lint task failing with 'Unexpected failure during lint analysis' and truncated console output: the full message and stack survive in the Gradle daemon log on the build host |
| [gradle-offline-license-evidence](skills/gradle-offline-license-evidence/) | Offline Gradle license and NOTICE evidence from releaseRuntimeClasspath, cached POMs, parent POMs and JAR notices; use when network access is unavailable and license coverage must be stated precisely |
| [gradle-offline-test-environment](skills/gradle-offline-test-environment/) | Prepare a reproducible Gradle test run from wrapper and build configuration |
| [gradle-tests-filter-wipes-reports](skills/gradle-tests-filter-wipes-reports/) | Targeted Gradle --tests runs replacing accepted Test task reports; preserving evidence and counting Android debug/release executions separately from unique tests |
| [kapt-metadata-provenance](skills/kapt-metadata-provenance/) | Diagnose kapt "Provided Metadata instance has version ..." errors by separating the metadata author, the processor's reader and the compiler into three independent checks |
| [kotlin-multiplatform-portable-boundary](skills/kotlin-multiplatform-portable-boundary/) | Moving Android/JVM Kotlin code into a Kotlin Multiplatform common module and proving that the boundary really holds |
| [kotlin-test-authoring-pitfalls](skills/kotlin-test-authoring-pitfalls/) | Kotlin JVM and Android test authoring failures |
| [kotlin-top-level-visibility-collision](skills/kotlin-top-level-visibility-collision/) | Kotlin Conflicting declarations or Overload resolution ambiguity after a top-level declaration becomes internal or public; package-wide visibility and naming diagnosis |
| [parser-fuzzing-jvm](skills/parser-fuzzing-jvm/) | Fuzzing hand-written format parsers and network-response handlers on the JVM (Kotlin/Java unit tests) so that the fuzzer finds real defects and the regression tests prove something |

### Git

| Skill | Covers |
|---|---|
| [git-hook-warning-behavior-test](skills/git-hook-warning-behavior-test/) | Test a warning Git hook against real commits in an isolated clone, not against the index or a subprocess mock |
| [git-log-directory-partial-clone](skills/git-log-directory-partial-clone/) | A pathspec that names a directory can make git log abort with code 128 in a partial clone when missing trees would be fetched from a promisor remote |
| [git-minimal-copy-initial-branch](skills/git-minimal-copy-initial-branch/) | A CI check that builds a minimal Git object copy fails with code 128 (ambiguous argument) or a suspiciously empty diff on main...HEAD although the working copy passes |
| [git-pathspec-prestaged](skills/git-pathspec-prestaged/) | Excluding a pathspec in git add -A does not unstage files already in the index, so a commit without paths still commits them |
| [git-quotepath-nul-path-matching](skills/git-quotepath-nul-path-matching/) | Use NUL-delimited Git output for machine path comparisons |
| [git-raw-artifacts-not-committed](skills/git-raw-artifacts-not-committed/) | Raw execution artifacts (full logs, binary archives, large text dumps) do not belong in git |
| [git-selective-branch-transfer](skills/git-selective-branch-transfer/) | Transfer a branch's changes into main selectively using three-dot diff, avoiding false deletions of files added to main after the branch diverged |
| [git-snapshot-stale-index-copy](skills/git-snapshot-stale-index-copy/) | Diagnose stale blobs in a Git snapshot built with GIT_INDEX_FILE, git add and git write-tree |
| [git-uncommitted-behind-origin](skills/git-uncommitted-behind-origin/) | Diagnose a sandbox worktree that shows uncommitted changes and a HEAD behind origin at the same time |
| [merge-author-from-git-history](skills/merge-author-from-git-history/) | Find who really changed a file when the history is a merge graph: read the merge subject instead of the git author field, use --full-history so the merge is not simplified away, and treat an unknown author as unestablished rather than a guess |
| [public-signature-caller-search](skills/public-signature-caller-search/) | Find every caller of a public constructor or function before changing its signature, including calls with named arguments that span multiple lines |
| [sparse-checkout-file-presence-trap](skills/sparse-checkout-file-presence-trap/) | Verify file presence in a repository with sparse checkout or skip-worktree: ls of the working tree lies, git ls-files and git cat-file tell the truth |

### Shell and PowerShell

| Skill | Covers |
|---|---|
| [bash-cli-input-validation-testing](skills/bash-cli-input-validation-testing/) | Validate user input in an interactive Bash wrapper around a command-line tool (nmap, ping, rsync, any scanner) and test it without the tool installed |
| [bash-set-u-export-same-line](skills/bash-set-u-export-same-line/) | Avoid 'unbound variable' crashes when exporting and immediately using a variable under bash set -u in the same command |
| [cli-unknown-command-stale-copy](skills/cli-unknown-command-stale-copy/) | A CLI answers 'unknown command' with the full command list for a command that its own help lists and whose handler exists in the source: the shell resolved a different (stale or shadowing) copy of the script |
| [flock-fd-inherited-by-background-children](skills/flock-fd-inherited-by-background-children/) | Diagnose inherited flock descriptors, deadlocks on independent opens, and advisory locks that were inspected but not held |
| [nested-shell-quoting](skills/nested-shell-quoting/) | Text that is silently mangled while passing through layers of shells, most often local shell to ssh to remote shell to heredoc to an inner interpreter |
| [pester6-file-scope](skills/pester6-file-scope/) | Writing Pester 5 or 6 tests whose helpers, paths, or $script: state sit at file top, where `It` blocks cannot see them |
| [placeholder-command-fail-closed](skills/placeholder-command-fail-closed/) | A stored sentinel that means 'no command' is still a non-empty string |
| [powershell-silent-wrong-results](skills/powershell-silent-wrong-results/) | PowerShell constructs that run without an error and produce a wrong result, and how to write scripts that fail loudly instead |
| [powershell-windows-single-file-test-pack](skills/powershell-windows-single-file-test-pack/) | Pack several PowerShell scripts and Pester files into one UTF-8 BOM bundle for a Windows runner that copies and executes a single .ps1 |
| [process-match-own-command-line](skills/process-match-own-command-line/) | Process searches that match the command line of the search itself - pgrep -f, pkill -f, ps \| grep and "is it busy" checks over ps args - especially when run through ssh or bash -c |

### Python tests

| Skill | Covers |
|---|---|
| [pytest-standalone-script-exit5](skills/pytest-standalone-script-exit5/) | A standalone Python check script exits with code 5 (no tests ran) under pytest although plain `python3 script.py` is green |
| [python-console-script-tmp-home-test](skills/python-console-script-tmp-home-test/) | Test a large console Python script whose path constants are captured at import time (H=os.path.expanduser('~'), all state derived from H) without pytest |
| [unittest-lambda-class-attr-bound-method](skills/unittest-lambda-class-attr-bound-method/) | A lambda stored as a plain class attribute of a unittest.TestCase becomes a bound method when called through self and fails with TypeError 'takes 1 positional argument but 2 were given' |

### Checks, evidence and review

| Skill | Covers |
|---|---|
| [cross-artifact-consistency-review](skills/cross-artifact-consistency-review/) | Accept work that spans several files by checking the joints between them, not each file alone |
| [cross-environment-test-stubs](skills/cross-environment-test-stubs/) | Tests that depend on the runner environment (CI runs as root, a developer machine runs as a regular user) must execute through stubs in both environments, not be skipped |
| [execution-context-evidence](skills/execution-context-evidence/) | Prove that something works for the party that will actually use it - a CI runner, a container, a service account, a sandbox with resource limits - and not only for you |
| [full-file-replace-lost-update](skills/full-file-replace-lost-update/) | Two writers that read a whole JSON (or other) file and replace it: an atomic rename prevents a torn write, not a lost update |
| [independent-test-oracles](skills/independent-test-oracles/) | Tests whose expected values repeat the implementation under test cannot catch an error in that implementation |
| [long-test-orchestration-waiting](skills/long-test-orchestration-waiting/) | Wait productively for long-running test infrastructure such as a cold Android emulator boot |
| [measure-real-output-before-trim](skills/measure-real-output-before-trim/) | Measure real lengths before shortening generated text |
| [mutation-control-for-regression-tests](skills/mutation-control-for-regression-tests/) | Prove that a new or repaired regression test can actually fail, with hand-made mutations as the control |
| [partial-load-of-live-directory](skills/partial-load-of-live-directory/) | Load a live data directory that also holds foreign files: keep the loader's clean contract, load the expected items one by one, list every foreign file and folder for a separate reconciliation, and never delete or rewrite them to make a batch call pass |
| [process-crash-durability-test](skills/process-crash-durability-test/) | Test that a write or transaction survives a process crash, without mistaking a graceful close, a second connection, or a throw hook inside a live object graph for a crash |
| [reproducible-build-verification](skills/reproducible-build-verification/) | Verify reproducible document or code builds when a successful dry-run or preview command never generated outputs |
| [rule-exemption-by-origin-not-marker](skills/rule-exemption-by-origin-not-marker/) | Designing exemptions in automated checks over commits, messages or documents: an exemption keyed by a marker the checked party can write itself is bypassed by adding that one marker |
| [search-quality-measurement-ground-truth](skills/search-quality-measurement-ground-truth/) | Measuring the answer quality of a search tool without fitting the measurement to the result |
| [search-tool-failure-vs-no-results](skills/search-tool-failure-vs-no-results/) | Distinguish a repository or document search tool that failed from one that ran and found nothing, and stop treating "no results" as proof of absence |
| [side-effect-empty-is-not-proof](skills/side-effect-empty-is-not-proof/) | A tool that performs a change (merge, build, sync) and then decides based on 'nothing changed' (empty index, empty output, same hash) must first check its own return code and an independent sign of work |
| [stale-lock-file-proof](skills/stale-lock-file-proof/) | A leftover lock file (a git index.lock, an operation marker) blocks commits after an interrupted run: proving who holds it, and why "no process found" is not proof |
| [stale-repo-documentation](skills/stale-repo-documentation/) | Verify reported defects against current code, tests, ADRs and other recorded decisions before planning fixes |
| [verification-command-matches-object](skills/verification-command-matches-object/) | Verify that a backup or status verification command actually proves the object named in the row |
| [verification-false-negatives](skills/verification-false-negatives/) | Design checks that cannot report absence when the thing is present, and diagnose ones that did |

## Related

[agent-team-field-notes](https://github.com/rozenpl/agent-team-field-notes) (in Russian) describes how a team of AI agents is organised: roles, file zones, gates, reviews and limits.

## License

MIT, see [LICENSE](LICENSE).

## Contributing

Examples must stay neutral: no real host names, addresses, people, customers or ticket numbers.
