---
name: mutation-control-for-regression-tests
description: Prove that a new or repaired regression test can actually fail, with hand-made mutations as the control. Use when a fix must be shown red before and green after, when a reviewer asks "would this test catch the bug", when the red run is only a compilation or import error, when a mutation run unexpectedly stays green, when a mutation patch silently did not apply, or when reports of a mutation run leak into the evidence. Covers mutating the fixed file instead of reverting to the old head, pristine copies, controls independent of the change, equivalent mutants, batching mutants in one Gradle run, running new tests against old Python code, safe restore, simulating an absent tool, and checks whose data set shrinks to zero.
---

# Mutation as the control for a regression test

## Red on the old head is not always available

- If the new test calls an API that does not exist on the old head, the "red" is a compilation error. Say exactly that in the report ("red only by compilation"), never "the old value was wrong". Then prove the behavior with a mutation of the new code.
- Before implementing a requested decision, check whether the current code already does it. If it does, the test can go red only by compilation, and the honest report is "the code already conformed, the document was wrong".
- When a UI test needs red without a compilation error, copy the test so it uses only the old API, run it on a stashed clean head, and leave tests of the new API to mutation control.

### Old Python code: unpack the package, not one file

To run new tests against old code, extract the whole package of the base commit into a separate temporary directory
(`git archive <base> <package-path> | tar -x -C <dir>`), including sibling modules, and add only the new tests. Compare
`git hash-object <extracted-file>` with `git rev-parse <base>:<path>`, and make sure imports resolve inside the temporary
copy, not in the current tree.

- Put sibling modules there as copies, not symlinks: code that looks for them through
  `dirname(realpath(__file__))` follows the symlink back to the original tree, and the "isolated" copy silently imports
  the current revision.
- If the test loads the script by a path relative to its own file, keep the same relative layout in the copy, and copy
  the root test configuration (`pytest.ini`) too: without it the collection scope changes.
- `ERROR` at collection or setup (a missing sibling module, for example) is not a red control. The target test must reach
  its assertion about the old behaviour, and an independent control must stay green. Then run the same set on the fixed
  code.
- Use synthetic data and stubs for external effects. Do not point a probe at a live system even if you expect an early
  refusal: this very check exists to find cases where the refusal does not work.

## Mutate the fixed file, not the history

- Mutate by replacing the specific condition in the *fixed* file (for example `if (true || showButton)`, `isBlank` to `isEmpty`, a removed character from a stripped-set constant, `repeated ||` to `false ||`). Reverting the whole file to the old head mixes the fix with unrelated changes and tells you less.
- Record the sha256 of the file before and after the mutation, and after restoring it. A restore that did not happen is the most common way to ship a mutant.
- Keep a pristine copy per file (`File.kt.good`) rather than one `.bak`: a second mutation call overwrites a single backup and the original is lost.
- Locate the mutation site by line number when the text occurs more than once (`ifEmpty { it.name }` twice in one file). Text replacement by first occurrence can edit the wrong function; anchor the search at the enclosing declaration.
- Produce a mutation patch with `git diff -- <that file>`, never plain `git diff > m.patch`. A plain diff also picks up unrelated edits in other files; if the patch then fails to apply, the "control" runs unmutated code and comes out green - a false confirmation.
- Prefer behavioral mutations that still compile (skip collecting warnings, do not pass the resource string, disable the normalization step). A mutation that breaks compilation tells you nothing about the assertions.

## Controls must not depend on the change

A control test is there to stay green under the mutation. If a control exercises the feature being mutated (for example it presses the very button the fix hides), it fails under the mutation and stops being a control. Write controls that reach their verdict without touching the changed path, then confirm they stay green with the mutant applied.

Useful controls are the neighbours of the fix: other Unicode spaces that must still be rejected when only one is accepted; the other input path that already worked; the default branch.

## Establish the behavioral fault before interpreting the run

Start with a test of the desired behavior, demonstrate its pre-fix failure where the
old API permits it, then implement the fix. When that baseline is unavailable, use a
compiling behavioral mutation rather than claiming a compilation failure tested behavior.

Before interpreting either red or green, confirm that the mutation both applied and
changes reachable behavior for the chosen input. A changed file hash proves different
bytes, not a different execution result. Identify the affected branch, input, and expected
wrong result; consult framework documentation or a focused probe if semantics are uncertain.

- A confirmed behavioral fault plus the intended assertion failure supports sensitivity.
- An unapplied patch is an invalid experiment.
- An equivalent mutation provides no evidence either for or against coverage.
- A behavior-changing mutant that stays green indicates a coverage or assertion gap.
- A red run caused by setup or compilation does not demonstrate regression detection.

Restore the unmutated implementation and run the complete relevant suite before completion.
A targeted green run alone does not establish that the mutation was removed everywhere
or that neighboring behavior still works.

## A surviving mutant is not automatically a test gap

When a mutant survives, ask whether it is equivalent. For example, removing a type check from a duplicate comparison survives when only one type ever carries the compared field; such a mutant is equivalent and must not be reported as a missing test. Explain the equivalence in one sentence in the report.

## When completeness was claimed: mutate against the previous test first

If a reviewer says the test checks less than it claims, prove the gap before closing it:

1. Apply a mutation that corrupts the unchecked part (for example one column of a mutable row).
2. Run the *previous* test: it stays green - the gap is shown.
3. Run the *new* test against the same mutant: it goes red.

The typical cause is a claimed completeness wider than the check actually applied.

### Before/after assertions on mutable data

- Snapshot equality is only valid for tables that the operation must not touch. For a table the operation writes, compare every column against the expected value and pin the list of columns in the test, so a new column fails the test until it is considered.
- Random or time-dependent fields are checked by invariants, not by equality: length, no reuse, `createdAt == updatedAt` inside a time window.
- Assertion messages must not interpolate whole state objects. A message built from `"$step"` can print sensitive test data into the XML report.

## Delivering red tests and running many mutants

- A test that is meant to stay red until a decision is taken (a finding, not a fix) must not be merged as an active test: it would break the suite. Attach it to the issue or mark it as an expected failure with a link to the issue.
- Several mutants can run in one invocation with `--continue`, which is cheaper than one build per mutant, but then attribute each red to its mutant by the failing test names, not by the run.
- A mutation run leaves its XML reports in the build output. Before collecting final evidence, re-run the green suite with `--rerun-tasks` so no mutant report survives in the evidence directory.
- After a script renames or moves logs, verify each piece of evidence by its content (the mutant applied, the failing test names), not by its file name.
- Backtick test names in Kotlin reject `:` and `;`; keep descriptive names to plain words.

Python: a mutant that replaces a string with one of the same length and is restored within the same second can
leave the mutant's `.pyc` valid (same size and mtime), so the control run after restore is falsely red. Delete the
`__pycache__` folders created during the run before the control run, and run with `-B` (it stops writing new cache,
not reading existing cache).

## Many items, one Gradle run

When several fixed items each need a red run: commit all fixes first, then apply every mutation by a script that
checks "found N (expected 1)" per replacement, run the tests once, and roll back with `git restore` of those files.
One Gradle run instead of one per item; each failing test must map to its own mutation.

To commit only one item's hunks from a file that holds two: `git diff -U1 -- file`, select the `@@` hunks by script,
`git apply --cached`, then `git commit` without paths (with paths git takes the whole working file).

Two mutations that break the same test through different assertions go into separate runs: the first failing
assertion hides the second. Run the mutation script in the background as one unit (apply, run Gradle, restore, write
the red tests to a result file with an end marker) and do not touch the code files meanwhile. Do not chain
`check && setsid nohup build &`: the whole list goes to the background and the "found N" output of the check is
lost; apply the mutation as one command and start the build as another.

Mutants in a batch can also mask each other without sharing a test. If one mutant stops writing a field, the check of
a second mutant in the reader of that field has nothing to read and stays green. Before reading a green line
in a batch, ask whether another mutant removed the input of this check; run that one alone.

When a build runs on another machine from a commit, make each mutant a commit on a temporary branch from the tip and
leave the working copy alone. Delete your temporary branches after the results (commit hashes, red tests) are recorded:
a build host that keeps a tree per branch fills its disk quickly.

A lighter variant when Gradle lives on another machine that runs a snapshot of your working copy: do the whole
mutation inside one script on that snapshot, so the local tree is never edited, not even "for a minute" (a mutated
common-source file left in the working copy ends up in the commit). The script, per mutant: replace by exact
pattern with the check "found N (expected 1)"; sha256 before and after; run `--tests <class>`; `git restore` the
file; sha256 again and compare with the original. After the last mutant run the full suite with `--rerun-tasks` on
the clean snapshot and count passed/failed from the XML reports, not from the exit code.

## A mutant the test misses: look for a fallback

A test that a value is restored can stay green under a mutant that drops the value: a second, older source still
supplies the same value, so the assertion holds for the wrong reason. The cure is the test data, not the assertion: use
a value that exists only in the source under test. When a mutant survives and a fallback exists, this is the first
thing to check.

## Count entries into the unit under test, not its final side effect

A guard test "the action must not start the scenario twice" that counts writes to the store can stay green under the
mutant. If the scenario has its own guard (`if (state.saving) return state`), removing the outer guard in the caller still
lets the second call enter the scenario; it just stops before the store. The code runs twice, so the mutant is not
equivalent, yet the test misses it.

- Attach the counter to the first side-effect-free call inside the scenario that runs before its own guard (an access
  gate, a validation hook), so every entry is counted.
- Optionally add a second counter on the store write, with a `CompletableDeferred` gate so the "saving" state is only
  reachable on purpose.
- Mutate by deleting the outer guard; the red must land on the entry-count assertion. A red elsewhere, or no red,
  means the protection is not live.

## Simulating an absent tool without uninstalling it

A regression test for the "binary is missing" branch (no interpreter, no JDK, no node) must not uninstall
anything, and it must not trust the host it runs on: on a machine where the binary exists, the test silently
checks the wrong environment and goes falsely green on other nodes.

Build a sandbox PATH instead:

1. Create a temp bin directory with symlinks to only the binaries the command still needs (for example the
   interpreter itself), and nothing else.
2. Run through `env -i PATH=<tmp bin> bash -c '<command>'` so no inherited environment leaks the real tool in.
3. Positive control first: the original command in this sandbox must fail with 127 (command not found). If it
   does not, the sandbox still sees the binary and the test proves nothing.
4. Then run the normalized/fixed command in the same sandbox and expect success (0).

In pytest this is an ordinary subprocess test, seconds per slice. The same construction covers any "tool absent"
branch; the 127 control is what distinguishes a real absence test from a test that merely ran on a well-equipped
machine.

## A shrinking remainder breaks two common probes

A check whose goal is to reduce a remainder (an exception list, leftover items) needs fixtures for both N→N−1 and N→0. Two usual samples are incompatible with that goal:

- Comparing the remainder length with a frozen constant fails as soon as one item is removed, and is meaningless at zero.
- Picking the first remaining item as the negative probe has no source when the remainder is empty.

Derive the expected set from the data source, not from a constant. Give the negative probe its own nonempty fixture that is not taken from the remaining set, and assert the refusal reason, not only that something failed. Check not only the validator but also the source of the mutation example.

How to recognise it: a review of a remainder-shrinking change finds a length comparison against the old N, or a mutation sample taken from the list being emptied.

## Report shape

For each mutant: file, exact change, sha256 before and after, which tests went red, which controls stayed green, restore confirmed. For the suite: one final green run on the clean tree after all mutants were removed.

## Restoring mutants from git

A mutation script that restores each mutant with `git checkout -- <files>` also wipes uncommitted work in those
files: commit everything before the run. Apply each mutant by an exact pattern with a check "found N (expected 1)".
When one file mixes changes of two items and must be committed per item without interactive `add -p`, build the
wanted version of the file elsewhere, `git hash-object -w <file>` and
`git update-index --cacheinfo 100644,<sha>,<path>`: the index gets that version, the working file is untouched.

## The validator's own rule table is part of the control

A validator that checks data against a rule table can pass for the wrong reason: the table is too loose, so a datum
that violates the rule still validates. Control the table as a whole:

- Keep one strictly correct fixture as the base; every mutant starts from it, so a red mutant is attributable to
  the mutation alone and not to a shaky fixture.
- Mutate the data, not the validator: 30 or more mutants, each breaking exactly one rule of one table entry.
- Every rule entry carries its own sample pair: a minimal valid datum the entry must accept and a minimal invalid
  one it must reject. An entry without samples is untested and counts as missing, not as covered.
- Each mutant has three allowed outcomes: rejected (green control), accepted (the rule is too loose - a defect),
  and a crash or an unparsable verdict. "Could not run" is never green.
- Report the count per rule as well as the total: one swallowing entry hides inside a good total.

## A self-check inside the module asserts the defect

A self-check written together with the fix often encodes the broken behaviour it was meant to catch: it asserts the
current, wrong output, so the module is green by construction and the defect passes CI.

- First make the self-check red on the old code: run it against the previous head, or against a temporary revert of
  the fix, and keep that red output as the control. A self-check that is already green before the fix proves
  nothing.
- Express the expectation as a rule - "no entry may repeat", "the count equals the number of rows" - not as a copy
  of today's value. A literal copied from the current output keeps the defect alive and calls it a contract.
- Add a separate control of the old condition: the counterexample that used to pass must now fail on its own, not
  only inside an aggregate.
- Record the exit codes of both runs, old code and new code, in the report. The pair is the evidence; one green
  run is not.

## A real permission failure instead of a mocked one

A mocked `PermissionError` hides how the operating system behaves in a directory without write permission. Run the code
under test in a separate process, as an unprivileged user, against a temporary directory with `chmod 0555`.

- Create log and lock files in advance: opening an existing file for append checks the file's permissions, not the
  directory's. The failure then happens exactly at the creation of a new name.
- Judge by files and logs, not by the fact that a function was called: the existing data is byte-identical, no state file
  appeared, and the log has one diagnostic line.
- Root ignores these permissions. Skip or fail the test when it runs as root instead of reporting a green result.

## The negative control fails on the signature: add a direct call

"New tests on the old file" is a weak control when every test fails with the same `TypeError` or `AttributeError`: the
call failed (a new signature), not the assertion about the defect. Add a probe of the substance: call the old function
directly on the data that showed the defect and compare the result with the expected one. Take the old file with
`git show <base>:<path>` into a temporary directory, together with the sibling modules it loads.

## A control measures one dimension

If the check under test is already red for unrelated reasons, the control is red with and without the planted defect
and proves nothing.

- Give the check a mode that evaluates only the target rule, and run the control in it.
- Separate three outcomes, for example: 1 - the target rule is violated (with the exact reason), 2 - bad input or a read
  error, 0 - green.
- The control counts only when the reported reason matches the planted defect. "It went red" without a reason is not a
  control.

## The revert is a separate command with its own check

Revert the mutation with a separate command and verify immediately that nothing is left (`grep` at the mutation site
and `git status`). Do not put the revert into the same pipeline as the test run: in `/bin/sh` a construct with
`PIPESTATUS` fails with `Bad substitution`, the chain stops before the revert, and the file stays mutated.

## Mutations in a copy, never in the reviewed tree

When the task forbids changing the reviewed code but requires a behavioural control, mutate a copy:

1. `git archive HEAD | tar -x -C <fresh-dir>` gives exactly the reviewed tree without `.git`; mutate the target
   file inside it and run the target test with `cwd` in that directory.
2. The working tree stays untouched, so the verdict remains bound to the recorded revision.
3. First run the unmutated copy in the same environment and record its result. Without that green run a red mutant
   may be caused by the copy itself. A test that reads history fails here for lack of metadata - report that as a
   scenario result, not as the control.
4. The mutant's failure must point at the checked behaviour - the expected assertion, message or test name - and
   not at setup, an import or missing metadata. If the check needs Git, verify the no-metadata scenario in its own
   separate run.
5. Record the mutation command, the number of failed tests and the exit code in the report.

## Overlay the old blob on one file

A green suite does not prove a claim such as "the forbidden string is gone from the source": the scanning test may have
become an empty search. Overlay only the checked file with its old content:

1. Unpack the new HEAD into an empty directory (`git archive <sha> | tar -x -C <dir>`) and check that both commands
   succeeded.
2. Extract `git show <old>:<path>` into a temporary file; only on success replace the checked file in the copy with it.
3. Run the scanning test in the copy. It must be red and name the same string.
4. On the new tree the same test is green, `grep -F` for the string returns 1 (not 2, which is an error), and a search for
   a neighbouring string that is certainly present succeeds.

## Two levels of negative control for a guard in a large script

When a guard is fixed in a large script and the live process must not run:

- One-shot: save the edited file to a temporary folder, restore the HEAD version into the copy
  (`git show HEAD:<path> > <file>`), run the new suite and get exactly the expected failures; then restore the edit and verify `git diff --stat` matches the saved delta. Save and restore
  are separate commands with their own checks.
- Permanent: inside the suite itself, a test replaces the guard function with the old logic
  (`monkeypatch.setattr(..., raising=False)` so the suite also runs on the original version) and proves that without
  the guard the unwanted input gets through. The suite can then say both "yes" and "no".

## A mutation must change behaviour, not compilation

A negative-control mutation that does not compile proves nothing: removing a guard can break a smart cast
(`result.id` after `if (result is Saved)` becomes an unresolved reference once the guard is gone). Rewrite the
mutation to keep it compilable - a safe cast `(result as? Saved)?.id ?: fallback` changes behaviour, not the
compiler's ability to build. Then a filtered `--tests '*ContractTest'` run must fail exactly the predicted tests
(the new ones and the old guards of the same invariants), neighbours green. Remove the mutations, verify tree
cleanliness (`git diff --exit-code`) before the final green run, and record HEAD, the command, the exit code and the
test counts.
