---
name: git-raw-artifacts-not-committed
description: "Raw execution artifacts (full logs, binary archives, large text dumps) do not belong in git. Commit only summaries and results; keep full logs on the test machine or in ephemeral storage. Use when a branch contains multi-megabyte log files, compressed archives of test output, or raw execution traces that should remain local."
---

# Raw artifacts do not belong in git

Full execution logs, binary archives of test output, and large text dumps are ephemeral diagnostic material.
They belong on the machine where the execution happened, not in version control. Git repositories should contain
only summaries, results, and the minimal evidence needed to reproduce or audit a run.

## The trap

An engineer runs a test suite, test environment, or build that produces verbose output:

- `logcat.txt` (thousands of lines of device logs)
- `artifacts.tgz` (a multi-megabyte archive of screenshots, videos, and logs)
- `run.log`, `env.log` (full execution traces)
- `build/output/` (intermediate build artifacts)

The engineer commits these files to the feature branch, either by accident (`git add .`) or because they seem
useful for debugging. The branch now contains multi-megabyte files that:

- Bloat the repository history (git stores every version permanently)
- Slow down clones and checkouts
- Are never read by humans (too large to review)
- Cannot be easily updated (binary files don't diff)
- Violate the principle that git tracks source code and configuration, not execution output

## The fix: commit summaries, keep logs on the test machine

Only commit files that a human would read during code review or that are needed to reproduce the result:

- **Summaries:** `run-summary.md` (test results, timing, pass/fail counts)
- **Configuration changes:** `.gitignore` updates to exclude the raw artifacts
- **Minimal evidence:** A single compressed file (`.gz`) only if it is the sole record of a critical failure
  and cannot be regenerated

Full logs, archives, and intermediate artifacts remain on the test machine or in ephemeral storage. The pull request
description or run summary should reference their location (e.g., "full logs at `/path/to/runs/<run-id>/`") so they
can be retrieved if needed.

## Required steps

1. **Identify raw artifacts in the branch.** Run `git ls-files` and look for:
   - Files larger than 1 MB (`find . -size +1M`)
   - Log files (`*.log`, `logcat.txt`, `run.log`, `env.log`)
   - Compressed archives (`*.tgz`, `*.tar.gz`, `*.zip`)
   - Build output directories (`build/`, `output/`, `dist/`)

2. **Remove them from git tracking (without deleting local files).** Use `git rm -r --cached <path>` to
   untrack the files while keeping them on disk. This is a normal commit; do not rewrite history with
   `git filter-branch` or `BFG Repo Cleaner` unless the artifacts contain secrets.
   Never use plain `git rm` when the file is the sole primary evidence of a result: it deletes the working
   copy along with the index entry, and an irreplaceable log is gone. `--cached` is the only safe form there.
   Keep raw evidence excerpts verbatim - do not "clean" whitespace or reformat them to satisfy a check; an
   edited excerpt is no longer evidence. Before an excerpt goes into git, check it for secrets and personal data:
   if it carries any, keep the original in closed storage and commit only a scrubbed excerpt, and scrub only
   the sensitive content - scrubbing is not reformatting to satisfy a check.

3. **Add them to `.gitignore`.** Prevent future accidents by adding patterns for the artifact types:
   ```
   # Execution artifacts
   *.tgz
   *.tar.gz
   logcat.txt
   run.log
   env.log
   /build/
   /output/
   ```
   Keep the leading slash on directory patterns: an unanchored `build/` also hides source folders with that name (see
   [gitignore-unanchored-build-swallows-sources](../gitignore-unanchored-build-swallows-sources/SKILL.md)). For modules
   list their own paths, for example `/app/build/`.

4. **Commit the removal and `.gitignore` update.** Use a normal commit (not `--amend` or `--force`):
   ```
   git add .gitignore
   git commit -m "Remove raw artifacts from tracking, update .gitignore"
   ```

5. **Write a summary.** Record the test results, timing, and pass/fail counts in
   `run-summary.md` or the pull request description. Reference the location of full logs: "Full logs at
   `/path/to/runs/<run-id>/`."

6. **Verify the branch is clean.** Run `git status` and `git ls-files | grep -E '\.(log|tgz|tar\.gz)$'`
   to confirm no raw artifacts remain tracked.

## A deletion commit already did the job - do not rewrite history after it

When the artifact was committed and then removed by a normal commit, the goal ("the branch tree no longer carries
it") is already achieved. Rewriting history afterwards (`filter-branch`, BFG, an interactive rebase) to erase its
*past existence* is a different, disproportionate goal:

- It changes every hash after the rewritten point - including commits that tickets, review comments and CI runs
  already reference. Those references now point at names under which the objects no longer exist.
- "The branch is not published yet" is not a justification: the hashes may already be referenced by reviewers and
  tooling, not only by the remote.
- If the maintainer declined a rewrite, leave the history as it is and continue the work.

History rewriting stays reserved for the one case where the content itself must disappear (secrets), and then it
is a separate operation agreed with the maintainer - not a cleanup step of the original change. A leaked secret must be
revoked first: rewriting history does not undo the leak.

If a raw file triggers a secret scanner on the history, keep two results apart: removing the file with an ordinary commit
cleans the current tree, but it does not close the finding in the old commit. Look at the finding by its safe attributes
(rule, commit, path, line) and decide with the maintainer how to resolve it. The shape or length of a match is not
enough to call it false. Until then the finding stays open; do not change scanner exceptions on your own to get a green
result.

## How to recognise the pattern

- The branch contains files larger than 1 MB that are not source code or configuration.
- The files are execution output (logs, archives, build artifacts) that would be regenerated on the next run.
- The files were added by `git add .` or `git add *` without reviewing the list.
- Nothing outside the repository records where the full logs are (because they are in the repo).
- The file is already absent from the tree via a deletion commit, yet a plan (or a confirmation request) still
  proposes `filter-branch` "to remove it from history", and the branch hash is already referenced elsewhere.

## The branch diff is the thing being reviewed

A clean working tree does not show what the branch carries. Diagnostic material gets there unnoticed: test runs,
mutated copies and unpacked trees collected in a subdirectory of the working copy, and then one `git add -A` takes them
all. Keep an unpacked tree outside the copy or in a directory that is already ignored.

Look at the composition of the branch before the pull request:

```bash
git diff --stat main...HEAD | tail -5
git diff --name-only main...HEAD | sed 's|/[^/]*$||' | sort | uniq -c | sort -rn | head -20
```

Only directories related to the change are expected there. Hundreds of paths in a helper directory mean the branch
carries garbage.

- If the unwanted files must not appear in the branch history at all, build a clean branch from main with the same
  meaningful commits (see [git-selective-branch-transfer](../git-selective-branch-transfer/SKILL.md)).
- Keep diagnostics outside the working copy or under a narrow ignore rule checked with `git check-ignore -v`.

## Exceptions

- **Critical failure evidence:** If a failure cannot be reproduced and the logs are the only record, a
  single compressed file (`.gz`) may be committed with the repository maintainer's approval - but only after its
  content has been checked for secrets and personal data. Compression protects size, not content, and the
  maintainer's approval to add a file is not permission to disclose what is inside it. Keep the original in
  closed storage outside the repository; commit a checked copy (scrubbed if anything sensitive was found),
  or, when the content cannot be cleaned without losing the evidence, do not commit at all and reference
  the closed location instead. Add a `.gitignore` exception for exactly the committed file.
- **Baseline files:** Some projects track baseline outputs (e.g., expected test results, reference screenshots).
  These are not "raw artifacts" because they are compared against current output and updated deliberately.

## Private working files stay outside the repository copy

Text meant for a tool - a handover note, a snippet with private content - is written to a location outside the working
copy. An untracked file is one `git add -A` away from being published, and it also makes every "is the tree clean" check
fail.

The same applies to copies of old code used to run new tests against a baseline. If those copies enter the branch, a
lint-suppression check can count their existing `# noqa` lines as new suppressions although the original code was not
changed. Keep such copies in a temporary directory outside the repository; if they already reached the branch, remove
them with an ordinary `git rm -r <dir>` commit.

## A work-in-progress commit does not launder raw artifacts

Raw run output that lands in a draft commit is still raw: review the final diff before the pull request, not only the
working tree. Untrack the files with a plain removal commit plus narrow ignore rules and keep the data on disk. In git
leave only minimal evidence: hashes, commands, host and the summary.
