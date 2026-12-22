---
name: git-quotepath-nul-path-matching
description: "Use NUL-delimited Git output for machine path comparisons. Apply when a list of changed paths is parsed line by line, when filenames contain non-ASCII characters, or when renames are split on a literal arrow."
---

# Matching git paths in a program: -z instead of C-quoting

A check "this path was not changed in the branch" that reads `git diff --name-only` and `git status --porcelain` line by
line and compares names with a list of allowed paths misses a changed file with a non-ASCII name. By default
(`core.quotepath=true`) git C-quotes non-ASCII paths (quotation marks and octal escapes), the line does not equal the real
path, and the list of changes is incomplete. Line output gives `"\321\204..."`, `-z` gives the raw path.

- Read the set of changes NUL-delimited: `git diff --name-only --no-renames -z` and
  `git status --porcelain -z --untracked-files=all`.
- For renames in `porcelain -z` the old path is the next field; check both.
- `core.quotepath=false` is fine for reading by a person but does not replace `-z`: quotation marks, backslashes and line
  breaks are still escaped, and ` -> ` can be part of a name. If the output was not parsed completely or the command
  failed, the check has not passed.
- Control on synthetic paths: compare the whole set of names, both sides of a rename included, with the expected set.

Sign: any program that matches paths from git output against lists (filters, allowlists); raw output with quotation marks
and sequences such as `\320\276` is escaped, and the paths have to be read through `-z`.
Counting files in a tree suffers from quotepath too, see
[sparse-checkout-file-presence-trap](../sparse-checkout-file-presence-trap/SKILL.md).
