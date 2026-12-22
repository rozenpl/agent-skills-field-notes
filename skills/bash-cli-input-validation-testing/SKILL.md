---
name: bash-cli-input-validation-testing
description: "Validate user input in an interactive Bash wrapper around a command-line tool (nmap, ping, rsync, any scanner) and test it without the tool installed. Use when a Bash regex accepts input it should reject, when BASH_REMATCH indexes point at the wrong part, when a reversed range such as 50-10 or an octet 256 passes validation, when numbers with leading zeros break arithmetic, or when the wrapped tool is not available in the test environment. Covers capture-group numbering with nested groups, splitting with parameter expansion, base-10 arithmetic, an edge-case list to run first, a stub binary in PATH that prints its arguments, and honest limits when the real tool never ran."
---

# Bash input validation for a tool wrapper, tested without the tool

## Nested groups shift BASH_REMATCH

Bash `[[ s =~ re ]]` uses POSIX extended regular expressions. ERE has no non-capturing group:
every pair of parentheses is a capture group, and `BASH_REMATCH[n]` counts opening parentheses
from the left.

A reusable octet pattern such as `(25[0-5]|2[0-4][0-9]|(1[0-9]|[1-9])?[0-9])` contains two
groups. Put it four times in an address pattern and "the fourth octet" is no longer
`BASH_REMATCH[4]`. A wrapper that compares the wrong captures as range start and end lets the range
`50-10` pass validation.

Do not build a large regex and pick captures by number. Split first, then validate each part:

```bash
t="192.0.2.50-10"
start=${t%-*}     # everything before the last '-'
end=${t##*-}      # everything after the last '-'
[[ $end =~ ^[0-9]{1,3}$ ]] || fail "bad range end: $end"
```

Each small regex has at most one group, and a mistake shows up at once.

## Numbers: compare as numbers, in base 10

- Compare with `(( ))` or `-le`/`-ge`, never as strings: `"9" > "10"` as strings.
- A value with a leading zero (`08`, `09`) is an invalid octal number in `$(( ))`. Force base 10:
  `(( 10#$n <= 255 ))`. Decide whether leading zeros are allowed at all, and test the decision.
- Check the order of a range explicitly (`start <= end`); a pattern cannot express it.

## Run the edge cases first

A test run with only well-formed input gives false confidence. Write the rejection
list before the happy path, and run it on every change:

| Input | Expect |
|---|---|
| `50-10` (reversed range) | reject |
| `256`, `-1` | reject |
| `/33`, `/0` (prefix out of range, if not allowed) | reject |
| `1-2-3` (two separators) | reject |
| empty line, spaces only | reject or re-prompt |
| `08` (leading zero) | the documented decision |
| `192.0.2.1; $(erase_demo_data)` (shell metacharacters) | reject |

## Pass input as data, not options

Quote every expansion, and put user input after `--` so a value that starts with `-` cannot
become an option of the wrapped tool: `nmap "${opts[@]}" -- "$target"`. Build options as an
array, never by concatenating a string that is word-split later.

## Test without the tool: a stub in PATH

When the wrapped tool is not installed (or must not run in the test environment), put a stub
with the same name first in `PATH`. The stub prints each argument on its own line in brackets,
so you can see exactly what the wrapper passes:

```bash
stub=$(mktemp -d)
cat > "$stub/nmap" <<'EOF'
#!/bin/sh
for a in "$@"; do printf '[%s]\n' "$a"; done
EOF
chmod +x "$stub/nmap"
printf '192.0.2.1-20\n80,443\n' | PATH="$stub:$PATH" ./scan.sh
```

The output shows whether the target arrived as one argument after `--`, and whether option
values were split where they should be. The wrapper must call the tool by name, not by an
absolute path, or the stub is bypassed. A stub can also return a chosen exit code to test the
wrapper's error handling.

## A wrapper that forwards its arguments

`printf '%q ' "$@"` with no arguments prints `''`, not nothing. A wrapper that builds a command line this way passes
one empty argument to the inner script, which then refuses with "unknown parameter" when the user gave none. Guard it:
`[ $# -gt 0 ] && printf '%q ' "$@"`.

Do not edit a script in place while it runs. Bash reads the file as it goes, by byte offset, so the running copy
continues from the old offset in the new text and does something nobody wrote. Wait for the end of the run, or write a
new file and `mv` it over the old one: the running process keeps the old file.

## Say what the stub did not prove

A stub proves the arguments, not the scan. If the real tool never ran, write it in the known
limitations in the report: "argument passing verified with a stub; no real scan executed".
A reviewer then knows what is left to check on a machine that has the tool.

## A script copied into a test tree loses its siblings

A self-test of a runner often copies the script alone into a temporary tree and replaces its collaborators with
fakes. When the script later starts sourcing a helper through its own directory (`. "$HERE/tools/helper.sh"`), the
copy has no helper: the fake path produces empty output or aborts, while the live path, run from the real tree, stays
green. Whenever a script gains a `source` or a call to a sibling file, copy that file into the test tree too, and
assert in the test that the helper's output is non-empty.

Run `bash -n` and `py_compile` from the repository root, on paths as `git diff --name-only` prints them (relative to
the root). `cd subdir && bash -n $(git diff --name-only ...)` looks for `subdir/subdir/...` and fails on files that
are fine.
