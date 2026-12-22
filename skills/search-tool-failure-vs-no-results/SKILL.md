---
name: search-tool-failure-vs-no-results
description: Distinguish a repository or document search tool that failed from one that ran and found nothing, and stop treating "no results" as proof of absence. Use when a search tool returns an empty or error-looking answer - an error exit code with no output, a "no results" message, or a fragment of a larger corpus - and you are about to conclude that something is missing. Also use when git log -S, git ls-tree or rg --files come back empty or short in a merged or nested repository. Covers why a failure exit code is not "no", why a clean "no results" still needs a positive control and a coverage check, why coverage never proves an approximate search is complete, how plain git and ripgrep listings hide files, and how to phrase a negative so it survives being wrong.
---

# A failed search and an empty search are different findings

## Short version

A search tool that exits with an error code and no output did **not** find nothing - it did not
run. A search tool that returns a clean "no results" ran, but that is still not proof that the
thing is absent. Before any negative conclusion, validate the instrument with a positive control
and check coverage; then phrase the result as "not found by this search", never as "not in the
corpus".

## The three outcomes, and what each means

| Outcome | Meaning | Action |
|---|---|---|
| a "no results" / empty message | the search ran | positive control + coverage, then "not found by this search" |
| an error exit code, no output | the search did not run | read the needed piece directly; do not guess the cause |
| an answer with paths | the search ran | read the found piece |

Why the distinction matters: the failure code and the empty answer are produced by different
machinery. Confusing them turns a broken search into a confident "there is nothing here", which
is exactly the false negative that sends you to rebuild something that was already working.

## "No results" is a negative claim, not a fact

1. **Positive control.** Run the same query for something you know is in the corpus (a
   repository name, a term from its README). If the control is found, the negative result is
   meaningful; if the control comes back empty, the tool cannot see what it should, and no
   negative conclusion may be drawn. The full treatment of why a check must be able to fail
   lives in `verification-false-negatives`.

2. **Coverage.** Confirm the target repository is in the corpus at all. But - and this is the
   part people skip - a present repository plus a passing control still does not prove the
   search is complete. An approximate (vector) search is incomplete by design: it ranks and
   returns a bounded set, so an empty top-N is not evidence that the corpus lacks the item. The
   honest conclusion is therefore "not found by this search", not "not in the corpus": the
   search is the limiting instrument, and the negative is scoped to it.

The complementary failure is a **nearby hit**. On a large file a semantic search can return a neighbouring topic when the asked phrase is absent. That hit is not confirmation. Confirm with `grep -F`; if it exits 1, the phrase is not in the file in this exact form.

3. **The exact form of the word.** An exact `grep` for a phrase in one grammatical case misses the other cases and
   every inflected form; the empty result then means "absent in this form", not "absent". Repeat over the stem or
   over several forms before concluding a negative - and especially before replacing the thing you were looking
   for. A negative is only as complete as the patterns behind it.

## An error exit code is not a negative result

Host reachability does not explain an error code: a live host can still return the failure code.
Do not assert which layer failed (network, permissions, container) without evidence; name
only what was checked (reachability) and what to check next. Do not re-run the same search
expecting a different answer.

## A zero exit code with stderr is not a complete answer

A check that accepts a command's answer by `rc == 0` and a parse of stdout ignores the third channel. A command can
exit 0 and still warn on stderr that the answer is partial; a test copy of the data with an added stderr warning and
a recomputed checksum then passes the check with code 0.

Treat non-empty stderr as a refusal regardless of the exit code (whitespace-only stderr counts as empty), and return
the reason before parsing stdout: "command X wrote to stderr with rc=0". Prove the fix with a negative control: the
old check on the stderr probe stays green, the new one turns red; a mutation that drops the stderr test is caught.
Recognition: a check reads the exit code and stdout and never mentions stderr.

## Reading a slice without leaking secrets

When the search fails, read the needed piece directly from the repository. Locate the file, and read a bounded slice with a tool that masks secret values
rather than printing the whole file - a whole-file dump through a raw command can carry keys or
tokens out. A slice gives "not found in this fragment", not "not in the file": a fragment is
not the file.

## Plain git and ripgrep listings that hide things

The same rule applies to commands that look exact. They can come back empty or short on a repository that was
merged into a larger one, while the thing is there:

- `git log --all -S<text> -- <path>` can find nothing although the commit exists. Use `--full-history` and
  paths from the repository root through `:(top)`. History simplification with a path limit drops side lines, and a
  plain relative path means something else from a subfolder. The control: search first for a line you know was added,
  and draw no conclusion until that line is found.
- `git log --format=%s -- <path>` after a `merge --no-ff` omits the merge subject. Git treats the file as TREESAME to
  the second parent and drops the merge from simplified history. Use `git log --full-history --format=%s -- <path>`; for
  authorship see [merge-author-from-git-history](../merge-author-from-git-history/SKILL.md). Control: plain log has no merge subjects, `git log --full-history` or `git log --merges` shows them.
- `git ls-tree <commit>` from a nested folder can print nothing for an old commit, since it lists relative to the
  current folder. Use `git ls-tree -r --full-tree <commit>`, then read the file by `git cat-file`.
- `rg --files` obeys ignore rules: it skips tracked files inside an ignored folder such as `tmp`, and hidden files. To prove a
  set of tracked files is complete, list them with `git ls-files`, or compare against a full walk.

## Done when

- a negative is phrased as "not found by this search" / "not found in this fragment", after a
  completed search with control and coverage, or after reading a slice;
- "not in the corpus" and "not in the file" are never said without that scoping;
- on an error exit code, the fact is obtained by reading a slice, and the cause is named as
  established or "not established";
- no file that may contain secrets is printed through a raw command.

## A template file for a pattern search must not contain empty lines

An empty pattern matches every line. A template file with a blank line - including a blank line between two comment
lines - therefore produces a result set that looks like a mass hit while nothing was actually found.

Check the count first per target (`grep -cE -f <templates> <target>`): a zero is expected when there is no match, and
a non-zero count is looked at directly (`grep -nEo -f <templates> <target>`) before it is believed.

## Prove the scanner can fail, on material outside the scanned tree

A scanner that returns zero matches and exit code 0 has not distinguished "nothing found" from "did not look". Run
the same scanner, with the same arguments, against a synthetic object placed outside the scanned tree that contains
what must be caught (a download piped into a shell, a recursive forced delete), and require a non-zero exit code and
the expected category lines. The sample is only scanned, never executed. Remove it afterwards.

Two further checks: the number of files the scanner claims to have examined is compared with
the real number of files, and a second run over an unchanged base produces an identical report - a
difference means the tool changed, not the repository.

State in the report that the scanner was shown to fail. It costs one run and removes the question "was the zero a
miss?".

## Do not rewrite a call to make a checker stop reporting it

Renaming a call does not change what the call does. If a checker flags a line, the fix is either to justify the line
on its own terms or to remove the operation - not to spell it differently so that the pattern no longer matches. A
pattern that disappeared from the report is not evidence that the operation is harmless; it is only evidence that the
report changed.

So keep the operation visible and state the boundary that makes it acceptable: which directory it is confined to, who
created the file it acts on, and when it is cleaned up. A reader who disagrees with that boundary can then judge the
line itself, instead of guessing what a differently spelled call would have done.
