---
name: verification-false-negatives
description: "Design checks that cannot report absence when the thing is present, and diagnose ones that did. Use whenever a check, script, query, collector or monitoring item reports empty, zero, \"not found\" or \"not configured\" while a UI, a screenshot or a colleague says otherwise, and before acting on any negative result: a file is missing, a setting was not applied, a queue is empty, a step never ran. Also use when writing a verification step or a test, and when a check passes in one environment and fails in another. Covers the positive control, three outcomes instead of two, privilege and platform mismatches, clustered state on another node, verdicts printed unconditionally, timeouts and truncation read as absence, quoting mangled in transport, regex dialects, field lists that empty nested objects, and testing a description instead of the artefact."
---

# Checks that report absence when the thing is there

Most advice about verification is about strictness: make sure the check is hard enough that a broken system cannot pass it. This is the opposite failure, and it gets far less attention despite costing more.

A check that wrongly reports **failure** does not merely waste time. It sends you to modify a system that was working. That is the usual mechanism by which working systems break during troubleshooting: nothing was wrong, the instrument said otherwise, and three changes later something is.

It is also self-confirming. You act on the negative result, re-run the same broken check, still get "no", and conclude the fix was insufficient rather than that the measurement is wrong. Each cycle adds changes and confidence in equal measure.

## Rule zero: prove the check can say yes

Before you trust a check that returns "absent", point it at something you **know** is present and confirm it returns "found". A check that has never produced a positive result in your hands is unvalidated instrumentation, and its negative output carries no information at all.

This is the single technique that catches most of what follows, because it is indifferent to the cause. Wrong privilege, wrong platform, mangled quoting, wrong node — the positive control fails in all of them, and it fails immediately, before you have changed anything.

```bash
# about to conclude "the setting is not in the config"
grep -c '<setting>' <file>          # 0

# validate the instrument first
grep -c '<something certainly in that file>' <file>   # must be > 0
```

It costs one command. Adopt it as a reflex specifically for negative results — positive results are usually self-validating, since it is hard to accidentally find a thing that is not there.

## Three outcomes, not two

The deepest structural cause is that most checks collapse two very different states into one output:

| Truth | Ideal output |
|---|---|
| The thing is present | found |
| The thing is absent | not found |
| **The check could not look** | **unable to determine** |

Empty output means both of the last two. A command that times out, gets truncated, hits a permission denial, or never ran because a previous step in the pipe failed, all produce the same silence as a genuine absence.

Well-designed tools already give you the third state, and callers habitually throw it away. `grep` is the everyday example — measured:

| Situation | exit |
|---|---|
| pattern found | 0 |
| pattern absent | 1 |
| file unreadable or missing | **2** |

So `grep -q … || echo absent` reports "absent" for a file that could not be opened at all, and `|| true` erases the distinction completely. Keep the three states:

```bash
if grep -q "$pattern" "$file" 2>/dev/null; then status=PRESENT
elif [ $? -eq 1 ];                        then status=ABSENT
else                                            status=UNABLE
fi
```

(`$?` in the `elif` is still grep's status, since nothing ran in between — verified.) Drop the redirect if you want grep's own message about *why* it could not read the file; the branching is unaffected.

The same tool supplies a second, sharper trap when a check spans several files or hosts. Measured:

```bash
grep -q alpha existing-file /nonexistent/path   # exit 0
```

**A match in one file makes the unreadable one invisible.** Aggregate checks inherit this: a loop over nodes that reports success because one node answered has not checked the others. Report per item, and treat "could not reach" as its own outcome rather than folding it into the majority verdict.

The same rule is what makes a monitoring collector trustworthy: one that prints `0` when it cannot read its data source is indistinguishable from a healthy quiet system, forever. It must fail loudly instead.

## Where false negatives come from

| Cause | How it looks | The tell |
|---|---|---|
| Check ran with less privilege than the thing it inspects | "file does not exist" | it exists; the *directory* was unreadable |
| Check ran on a different platform or build than the target | passes locally, fails on the target, or the reverse | a build-time limit differs between the two |
| The effect landed on another node | "not in the log" | clustered state; the log is on the owner |
| Output printed unconditionally | a confident verdict on every run | the verdict never varies with the data |
| Command timed out or was truncated | empty result | slow source, large scan, hard limit |
| Quoting mangled in transport | a query that matches nothing | it works when run directly |
| Tested a description, not the artefact | "the logic is right" but the file is wrong | the test never opened the shipped file |
| Ambient state made the run unrepresentative | "nothing happened at all" | a cache, an existing session, a saved cookie |
| The query narrowed the answer away | an empty field, object or column | the same query without the narrowing returns the data |
| A regex dialect reinterpreted the pattern | a filter pipe empties a non-empty stream, no error | an independent count (`--stat`, `wc -l`) says the lines exist |

The rest of this section covers the ones with non-obvious mechanics.

### Privilege runs in both directions

Checking as a **more** privileged identity than the real consumer hides failures; checking as a **less** privileged one invents them. Both are common, and the second is what produces phantom absence: a test for a file under a root-owned directory returns "missing" to an unprivileged reader, because the traversal failed, not the file.

Run the check as the identity that will actually do the work, if you are allowed to use that account, and keep it
read-only. For a monitoring agent that is the agent's own account, not your shell:

```bash
sudo -u <service-account> <read-only check>
```

### A build-time limit makes a config unvalidatable elsewhere

Some software has ceilings fixed when the binary is compiled, not settable at runtime. Validating a configuration on a machine whose build differs from the target gives a result about the wrong system - in either direction. Two packages of the same version can differ in such a limit, the error may not name the real reason, and raising the limit in the configuration file is then impossible.

Where this applies, run the validation **in a container or on a host matching the target platform**, and gate on the limit explicitly rather than assuming the parse result transfers.

### In a cluster, the effect lands where the state is

A side effect appears on the node that owns the relevant state — a session, a lock, a cache entry — which is not necessarily the node that answered the request. Checking only the node you sent traffic to reports absence while the system is behaving perfectly.

Pinning traffic to one node does **not** fix this, and believing it does is what makes the case expensive: the request is pinned, the state is not.

Find the node that owns the state, or check every node, and record which nodes were inspected and which could not be
reached. Do not repeat the side effect to find out where it landed.

### Verdicts must be derived, not printed alongside

```bash
# wrong: prints the conclusion whatever happened
<query> ; echo "not configured"

# also wrong: pipeline failure is invisible
<query> | grep -q <pattern> && echo present || echo absent
```

The second is subtler. `grep -q` returns non-zero both when the pattern is absent and when the input never arrived, so the `absent` branch absorbs every upstream failure — a bad query, a dropped connection, an authentication error.

Make the verdict a function of the data, and check the data arrived at all. A "no results" answer from a query that was never valid is the same string as a real empty result set.

The same shortcut hides inside one's own CI scripts. In a shell the exit status of a pipeline is the status of its
**last** command, so `./check.sh | tail -3` reports success whenever `tail` succeeds - including a run whose check
failed. Run the check without a pipe and read its own status; where shorter output is wanted, write the output to a file
and capture the status first (`set -o pipefail` and `PIPESTATUS` are not available in every `/bin/sh`). "The checker you run must be the checker whose status you report" is the general form.

### Transport rewrites the thing you sent

A command carrying quotes, `$`, or backslashes through several layers — a local shell, then SSH, then a remote shell, then a client that parses its own argument — arrives different from what you wrote. It usually still runs, and returns a legitimate empty result for a query nobody intended.

Symptom: the check works when run directly on the target, but returns nothing through the chain.

Put the check into a script file, copy the file to the target, compare its hash and run it by path. See
[nested-shell-quoting](../nested-shell-quoting/SKILL.md).

### Test the artefact you ship, not your account of it

A test written against a paraphrase of the logic tests the paraphrase. It passes or fails on your understanding, which is the thing under suspicion.

For example, a harness that rebuilds the strings a script is supposed to emit can report a defect in a correct script, because the bug is in the harness itself.

Read the file that will be deployed, and assert on **its** bytes. The equivalent for configuration is the difference between "the file contains the line" and "the running process reflects it" — which is a different check entirely, and the only one that matters.

### A test that builds its own copy of the external format

The strongest form of this mistake is a test that *encodes* the format it is supposed to check. A parser for an
external system's format is verified by a test that builds the sample with the parser's own assumptions, for example
one text encoding while the external system emits another. Code and test agree, the suite is
green, and the feature fails on the first real input.

Three steps close it, in this order:

1. Compare the encoding with the external system's own source, binary or documentation - not with your notes
   about it.
2. Use a sample produced outside your code: by the external system's own encoder on synthetic data, or a sanitized
   sample that keeps the byte format. Do not put a live token into a test.
3. Mutate your code towards the real format: if the test does not go red, it was pinning a fictional format.

Recognition: the fixture is built by the code under test, or by the same language and assumptions as it; the test
never sees a byte sequence produced outside the repository.

### A freshness check may compare with the committed version

If a generated file looks fresh but the check reports a difference, find out what it compares with: the blob in `HEAD`,
the index or the working tree. For a tracked file without Git filters compare `git rev-parse HEAD:path/to/output` with
`git hash-object path/to/output`; `git rev-parse :path/to/output` shows the blob in the index. Staging the regenerated file
does not change `HEAD`, so a check designed for committed files stays red until the commit. Do not change the generator
to make an expected difference disappear.

A green line of one check before a timeout says nothing about the remaining checks. Record such a run as incomplete.

### The narrowing removed the thing you were looking for

Asking a tool for *part* of an answer — a field list, a projection, a path expression, a column selection — introduces a second way to get "absent": the data is there and the narrowing dropped it. The result is indistinguishable from real absence, because both are an empty value.

A common example: a CLI field filter, asked for an attribute that is itself an object, may return the object **empty** unless its children are also named:

```
--fields 'id,details'        →  "details" : { }                 (always, even when populated)
--fields 'id,details(label)' →  "details" : { "label": "test" }   (synthetic record)
```

Nothing warns you at the point of use, and the empty object reads exactly like a record with no attributes. Check the help of the tool for how nested fields are named.

The same shape appears elsewhere: naming a nested key at the top level of a field list (it is silently not there), a `jq` path that does not match returning `null`, an API `?fields=` parameter, an inner join that drops the rows you wanted to count.

**Remedy: when a narrowed query says "absent", validate the projection before believing it.** Widen the query
by the one field you need, or use a synthetic record known to be populated: "fetch all fields" also pulls personal data
into the log. Confirm the data exists, then narrow for readability. The widened query is its own positive control.

### A wrapped PDF cell is not a contiguous text string

An item visible in a PDF table can fail a literal string check. The cell may span several physical lines. Compare ordinary `pdftotext` output with `pdftotext -layout` on the same file: layout preserves column positions and can place a neighbouring cell's token on one of the wrap lines, while ordinary mode may keep the title's words together and emit the number as a separate block. One token order is not a universal symptom — record which extractor mode and which cell width reproduced it. Flattening the whitespace of a whole row does not reconstruct the cell.

To isolate a layout change, render the baseline and candidate afresh and apply the same checker and extractor version to both. Compare distinct missing items, not just the number of diagnostics (one item can be reported more than once). With the same tool, compare a narrow cell and a wide cell, then separately replace the title: a wrap-tolerant pass is not a title-identity pass. A pass on the wider layout alone proves nothing about the narrower one.

### Ambient state makes a run unrepresentative

Caches, existing sessions, saved credentials and previously accepted prompts all cause a flow to take a shortcut, so the step you meant to observe never executes. It reads as "nothing happened", which is easy to mistake for a broken system rather than a skipped path.

An interactive flow with an active session can be skipped **in its entirety** — no form, no event, no log line. Use a clean context: a private window, a fresh profile, a cleared cache, a new session. State this in procedures, because whoever runs it later will not think of it either.

The working directory is ambient state of the same kind. A function that reads a file from a relative path (`".state/notes.md"` joined to an optional field, a bare file name) returns "absent" or a stale value depending on where the test was started. The same test can pass in a copy without the file and fail in an ordinary copy. Run such a test from two directories - the copy root and a temporary directory outside the tree - and require an explicit path in the fixture; a difference between the two runs is the proof that the test measures the directory rather than the logic.

## When a check contradicts a human

Someone says it works and shows you a screen; your check says it is not there. The screenshot is the system. Your check is an instrument of unknown quality that has just disagreed with direct observation of the thing itself.

Suspect the instrument first, and go find the specific defect rather than re-running it. The same applies to a check that contradicts a second, independently constructed check — and to evidence that arrives through a viewer: a rendering artefact in a search result can make a correct file look corrupted. Confirm through a different path before concluding, because the artefact and your view of the artefact are not the same object.

This is not deference. It is that a claim from someone looking at the running system outranks a claim from a check whose positive control you never ran.

## Writing checks that cannot lie quietly

- **Fail loudly, never quietly zero.** Any collector, script or gate whose data source can be unavailable must be able to say so. Silence and zero are answers about the world; "I could not look" is an answer about the check.
- **Set an explicit timeout and treat expiry as unable-to-determine.** Otherwise a slow source becomes an absent one.
- **Prefer a check that reads the effect** over one that reads the command's exit status, and prefer the artefact over your model of it.
- **Anchor a positive control inside the check.** If a search over a data set is meaningful, so is confirming the data set was non-empty.
- **Record what a negative result was validated against**, in the procedure. "Returned empty; positive control on <known-present item> returned 1" is a finding. "Returned empty" is a rumour.

## Checklist before acting on a negative result

- the check has produced a positive result on something known to be present
- it ran as the identity that does the real work, or the difference was recorded
- it ran on, or against, the target platform and build
- for distributed systems, the node that owns the state was checked, and unreachable nodes are listed
- the verdict is computed from the data, and upstream failure is distinguishable from no data
- the command did not time out or get truncated
- nothing between you and the target re-parsed the command
- the assertion is against the shipped artefact, not a restatement of it
- if the query was narrowed, it was compared with a wider query or a populated synthetic record
- the run started from a clean context, if a cache or session could skip the path
- if a human's direct observation disagrees, the instrument was re-derived rather than re-run

## `grep` that skips binary files

On some hosts `grep` is an alias or wrapper for ugrep, which silently skips binary files in recursive search: `grep -rl`
over an unpacked APK (dex, resources.arsc) returns 0 files, so "no test strings left" looks proven. Search binaries with
`/usr/bin/grep -la` (or `strings -a`), and always include a positive control: a string that must be there (the
known non-sensitive fixture marker) has to be found by the same command.

The same wrapper may reject a pattern file written for GNU grep: `grep -iEf patterns.txt` exits 2 (pattern error),
not 1, and a check that only looks for "no output" reports the tree as clean. Call `/usr/bin/grep` explicitly in
cleanliness checks, treat exit code 2 as failure, and prove the search with a planted line that must match.

## `grep` without `-E`: `\+` is a quantifier, not a literal plus

Filtering the added lines of a diff with `git show <commit> -- <file> | grep -E '^\+' | grep -v '^\+\+'` looks
symmetric, but the second grep runs in BRE: without `-E`, GNU grep reads `^\+\+` as "a literal plus at line
start, one or more times" - the first `\+` after the anchor becomes a literal `+`, the second is the "one or
more" quantifier. The pattern therefore matches **every** line that starts with a plus, not just the `+++`
header, and `-v` removes the whole stream of added lines. The pipe prints nothing and raises no error while
`git show --stat` reports a hundred added lines - the empty result reads as "wrong file path" or "no changes",
a false negative about the diff.

Name the dialect explicitly (`-E` for ERE; `[+]` is a literal plus in both dialects). Do not tell headers from data by
the number of plus signs: `grep -E '^\+[^+]'` loses added lines whose content starts with `+` and empty added lines, and
even the prefix `+++ ` can occur inside a hunk. Use the position in the patch. For an ordinary two-way Git diff (not a
combined merge diff):

```sh
git diff --no-color --no-ext-diff --no-textconv -U0 BASE HEAD -- |
  awk '/^diff --git / { in_hunk = 0 } /^@@ / { in_hunk = 1 } in_hunk && /^[+]/'
```

Check the exit code of Git separately or enable `pipefail` where the shell has it: the filter succeeds on empty input. For
a positive control use a diff of two files with known additions: an ordinary line, a line that starts with `+`, a line
that starts with `++ `, and an empty line. All additions must survive and both `+++` headers must disappear.

## Link checks over a published subset

"0 broken links" from a checker that reads only `[text](path)` and `docs/...md` patterns misses bare file names,
snapshot directories and paths inside code blocks. When checking a release tree that is a subset of a repository,
match every path-like token in the text against `git ls-files` of the release tree and its directories; treat
external repositories and build outputs separately. Prove the checker on a tree with known broken links first.

## A completion marker created empty passes at once

A background build that does `: > done.flag` at start and appends on finish makes `[ -f done.flag ]` true
immediately: the wait loop "finishes" before the build. Wait for the content (`grep -q FINISHED done.flag`) or create
the marker only at the very end, and check the exit code written into it.

## A suffix glued onto a truncated prefix is not at line start

After `prefix[:N] + block` with no newline between them, the block marker sits in the middle of a line. A search
that requires the marker at the start of a line (`^marker`, or «the text starts with the marker») reports the
block missing. The same pattern without the start-of-line anchor finds it; cutting at the marker's position in
the text recovers the block.

Search the marker by position (`str.find`, an unanchored match) and cut immediately before it. Do not require a
line boundary that concatenation has already destroyed, and do not treat the whole glued paragraph as the block
because a line-start search failed.

How to recognise it: after the glue, «starts with the block marker» is red although the marker is present;
`grep -e '^marker'` is empty and `grep -e 'marker'` is not. Positive control: a file whose marker is truly at
line start must still match the anchored form, so the unanchored cut is not the only check you keep.

## A fetched ref is not a fresh ref, and a minus in cherry is not a transfer

Two independent green signals can both lie about the completeness of a published branch:

- `git fetch` exits 0 while the tracking ref still points at the old object. Rename the published branch on a
  throwaway bare origin and keep the old local tracking ref; a fetch without `--prune` succeeds and leaves the stale
  ref in place. "The fetch succeeded" is not freshness of that ref.
- `git cherry` prints a minus for every commit of the branch, yet content exists only in a merge commit. Make ordinary
  commits on two branches and add a tracked file only inside a merge commit (`merge --no-commit`, add the file, commit),
  then carry only the ordinary commits into the main branch. Cherry compares patch ids of non-merge commits and never
  sees the file that exists only in the merge.

Controls: compare the presence of the ref on the source, and treat merge commits separately by diffing the merge
against its first parent. Run both negative flows with real git, not a stub - the point of the control is what git
does with a renamed branch and with a merge-only file.

Recognition: "fetch exit 0" used as proof that a specific tracking ref is fresh; every minus line of `git cherry`
read as "all content was transferred".

## The same outcome from two different branches

If the main path and the fallback pick the same candidate on the test data, a green assertion about the final candidate
does not check which branch ran. Choose paired inputs that differ only in the tested condition: one candidate that the
main path accepts and the fallback excludes, and the reverse.

For a byte comparison, appending or dropping a byte is a weak mutation: a length comparison catches it too. Change bytes
while keeping the length (swap two different fragments); for a sync tool keep the modification time the same as well.
