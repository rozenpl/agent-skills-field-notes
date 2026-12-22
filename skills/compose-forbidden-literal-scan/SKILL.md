---
name: compose-forbidden-literal-scan
description: "Review forbidden Jetpack Compose color, dimension and animation literals in Kotlin files. Use when grep reports suspend as a .sp violation, a literal scan returns no matches, or a design-token check needs evidence rather than raw match counts."
---

# Compose forbidden-literal scan

## Why a candidate is not a violation

In a regular expression, an unescaped dot matches any character. Searching for `.sp` therefore matches `usp` inside `suspend`, producing findings on unrelated coroutine declarations. Escape the dot: `\.(dp|sp)` finds suffixes such as `16.dp` and `x.dp` without that false match.

Even the corrected expression is only a candidate finder. It also matches comments, string contents and identifiers with a matching prefix. It cannot parse Kotlin or decide whether a variable-based dimension conversion violates a particular design-token policy. Do not turn match counts into violation counts.

## Procedure

1. Establish the policy and file scope. Identify which UI files prohibit inline colors, dimensions or animation parameters, and where token definitions are allowed. A declaration in the permitted token layer is not automatically a violation.
2. Search the selected Kotlin files with this extended regular expression:

   ```bash
   grep -nE 'Color\(0x|tween\(|\.(dp|sp)' Screen.kt AnotherScreen.kt
   ```

   Use explicit files or an independently checked file list. Recursive searching must remain confined to the intended source scope, not generated files or archived copies.
3. Inspect each matching line with enough surrounding context to classify it. Exclude text inside line comments, block comments, ordinary strings and triple-quoted strings. Multiline comments and strings may start before the matching line, so that line alone may be insufficient.
4. For executable code, apply the actual policy. `16.dp` is an inline dimension; `x.dp` is a conversion whose acceptability depends on the origin of `x`. `tween(` identifies a call, not proof that its arguments are forbidden constants. Record the file, line, relevant code and policy reason for each confirmed violation.
5. Validate the search with a disposable copy containing known candidates: `16.dp`, `12.sp`, `Color(0xFF112233)` and `tween(100)`. Run the same expression through the same invocation path. Confirm that each is found. Include `suspend fun load() {}` as a nonmatching control. Do not modify the reviewed source just to test the scanner.
6. State the coverage boundary. This pattern does not cover all Kotlin syntax: whitespace before parentheses, split calls, aliases and other construction forms can escape it. Read the relevant code or use a Kotlin-aware check when the requirement is broader than these textual forms.

## Quoting and exit status

The shell command above uses single quotes and one backslash before each regex metacharacter that needs escaping. Extra serialization layers may require additional escaping in their own source representation; verify the expression received by grep rather than copying backslashes blindly. Over-escaping can produce an invalid expression such as an unmatched parenthesis.

For grep:

- Exit `0`: at least one candidate matched; classify the matches.
- Exit `1`: no candidates matched this pattern in the files searched.
- Exit `2`: an error occurred; this is not a clean scan. Inspect the diagnostic and fix the invocation.

A positive control proves that the invocation can detect the planted forms. It does not prove complete Kotlin coverage, correct file enumeration or absence of other prohibited forms.

## Completion evidence

Report the file scope, expression, exit status, control result and classified findings separately. A defensible empty result is: "No candidates matched the specified expression in the selected files; the planted controls were detected. Other syntax forms were not exhaustively checked."

Do not report "no forbidden literals" solely because grep returned no output. Do not reject a file solely because grep found policy text in a comment or example string.

## A regression test of the scanner lives outside the scanned tree

A test that proves the forbidden-literal scanner can fail must contain a forbidden literal. Keep that material in a
temporary repository outside the scanned tree and point the scan at it: the scanned tree then holds no sample, and no
exclusion is needed to keep the scan honest.

- Run the scanner against the temporary fixture and require both outcomes: a non-zero exit with the planted line
  reported, and exit 0 with nothing reported on a clean fixture. A red result alone does not show that the scanner
  tells the two apart - a scanner that flags everything looks identical.
- Report the fixture's own paths, relative to it, and delete the repository afterwards.
- Never apply this to production code, configuration, secrets or to the checks themselves. Keeping a literal out of a
  file so that a mechanical check stops seeing it is suppression, not a test: suppression grows only through an
  explicit, reviewed exception process. A check's false match is settled by explaining it in the report, never by
  rewriting the checked object until the check returns 0.
- When the copy you examined is the checked-out one, say so: the hash of the executed file must equal the hash of the
  committed one
  ([execution-context-evidence](../execution-context-evidence/SKILL.md)).
