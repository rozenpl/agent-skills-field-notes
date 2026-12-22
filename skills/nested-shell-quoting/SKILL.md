---
name: nested-shell-quoting
description: Text that is silently mangled while passing through layers of shells, most often local shell to ssh to remote shell to heredoc to an inner interpreter. Use when a script sent over ssh fails with a syntax error that is not in the source, when words vanish from generated text, when a variable expands to nothing or to the wrong host's value, when backticks or dollar signs in a document are replaced by command output, and before sending any multi-line script or non-ASCII text through ssh. Covers the expansion order across layers, quoted versus unquoted heredoc delimiters, the transfer-then-execute pattern that avoids the problem entirely, and how to tell a quoting failure from a real bug in the code being sent.
---

# Quoting through nested shells

## The shape of the problem

A command typed once passes through several interpreters before it runs:

```
local shell (and its heredoc)  ->  ssh  ->  remote shell  ->  python / bash / sed
```

**Each layer consumes one level of quoting and performs its own expansions.**
The text that finally executes is not the text that was written, and the
difference is usually invisible until something breaks.

What makes this expensive is not the failure but the *diagnosis*: the error
message points at the inner script, so the search starts in the wrong place.

## Rule one: quote the heredoc delimiter unless you want expansion

```bash
ssh host 'python3 -' <<PY       # UNQUOTED: the LOCAL shell expands the body
print("$HOME")
PY

ssh host 'python3 -' <<'PY'     # QUOTED: the body passes through untouched
print("$HOME")
PY
```

Keep the heredoc outside the quoted remote command, as above. `ssh host 'python3 - <<PY'` with the body on the following
local lines does not work: the remote shell sees a heredoc without a body, warns that it was "delimited by
end-of-file", and python gets empty input, possibly with exit code 0.

An unquoted delimiter means that the shell that reads the heredoc substitutes `$variables`,
`` `backticks` `` and `$(command)` **inside the document body** before the inner
interpreter ever sees it. Here that is the local shell. If the whole heredoc, body included, sits inside the quoted
remote command, it is the remote one.

This bites hardest when the document is prose rather than code. Markdown that
mentions a command name in backticks becomes markdown with that command's
*output* spliced in:

```
before:  both `hostname` and `some-local-tool` were found, control passed
after:   both  and , control passed
```

Both words were executed as commands. One printed nothing, the other printed a
usage message to stderr. Neither produced an error the caller would notice, and
the file was written with the words missing.

**Symptom to recognise:** words disappear from generated text, or usage/help
output appears where prose should be.

## Rule two: know which shell owns each `$`

```bash
ssh host "for a in one two; do echo $a; done"    # WRONG
ssh host 'for a in one two; do echo $a; done'    # right
ssh host "for a in one two; do echo \$a; done"   # also right
```

In the first form the *local* shell expands `$a` before ssh is invoked. Locally
`a` is unset, so it becomes an empty string and the remote loop echoes blank
lines. Nothing errors.

**Symptom to recognise:** a loop or script produces empty values for variables
that obviously have content on the remote side. Every iteration is empty,
not just some.

## Rule three: single quotes cannot nest

There is no escape for a single quote inside a single-quoted string. Attempts
to nest produce an unterminated string, and the error surfaces at the end of
the command rather than at the quote:

```
bash: -c: line 84: unexpected EOF while looking for matching `''
```

The line number points at the end of the input, not the offending quote. This
misleads: the instinct is to look at line 84, where nothing is wrong.

**Symptom to recognise:** "unexpected EOF while looking for matching" with a
line number at or near the end of a long command that contains apostrophes,
possessives, or quoted words in prose.

## The pattern that avoids all of this

For anything longer than one line, or containing any punctuation at all:

```bash
# 1. write the file locally with a real editor/tool, not by echoing
# 2. transfer it as raw bytes
ssh host 'cat > ~/script.py' < ./local/script.py
# 3. execute it remotely
ssh host 'python3 ~/script.py && rm -f ~/script.py'
```

Nothing is interpreted in transit: `cat` reads stdin and writes bytes. The
script arrives byte-identical, including quotes, backticks, dollar signs and
non-ASCII text. On a shared host use a private directory, not a predictable
name in `/tmp`.

**This is the default for scripts.** Inline heredocs are for one-liners where
the whole command is visible at a glance.

The same applies to commit messages, documents and any text with punctuation:
write the file, then `git commit -F file`, rather than passing it inline.

## Prose that quotes commands

A note or report often quotes shell commands. Passed as a double-quoted argument, such text still undergoes
substitution: `$(...)` and backticks inside it are executed. Pass it through standard input with a quoted heredoc
delimiter, or as a file:

```bash
note-tool add <<'EOF'
...prose with `backticks` and $(substitutions) as examples...
EOF
```

If a tool or a policy refuses the command because of what it contains, that is not a quoting problem: ask whoever is
responsible for the rule instead of looking for another way to pass the same text.

## Non-ASCII adds a second, independent failure

Encoding is a separate layer from quoting and fails separately:

- output can be mangled by the *terminal* while the file on disk is correct;
- `printf` on some platforms interprets `\U` inside its format string as a
  Unicode escape, so a Windows path like `C:\Users\...` produces
  "missing unicode digit for \U";
- a document read with the wrong codec shows plausible-looking garbage rather
  than raising.

**Do not diagnose an encoding problem from terminal output.** Write to a file
and read the file with a tool that decodes explicitly. If the file is right,
the problem is display, not data.

For `printf`, prefer `printf '%s\n' "$text"` over putting the text in the format
string: `%s` consumes the argument literally and no escapes are interpreted.

## Telling a quoting failure from a real bug

Before debugging the inner script, ask one question: **does the error describe
something that is not in the source?**

| Observation | Verdict |
|---|---|
| syntax error at a line that looks fine | quoting: what arrived differs from what was sent |
| variable empty everywhere, never populated | expansion happened on the wrong side |
| words missing from generated prose | unquoted heredoc executed them |
| error mentions a command you never called | backtick or `$()` in the body was executed |
| script works when run locally, fails over ssh | transport, not logic |

When in doubt, transfer the file and run it remotely. If it then works, the code
was never the problem.

## Verifying before executing

For a script that will modify something, transfer it and check it arrived intact
before running it:

```bash
ssh host 'cat > ~/s.py' < ./s.py
ssh host 'sha256sum ~/s.py'   # compare with the local sha256sum
ssh host 'python3 -m py_compile ~/s.py && echo parses'
```

A parse check costs one round trip and catches every mangling that produces
invalid syntax. It does not catch mangling that produces *valid* syntax with
different meaning, which is why the quoted delimiter matters more than the check.

## Do not edit a script that is still running

Bash reads a script file as it executes. Editing a wrapper while it waits on a long command (a Gradle build, for
example) can make bash resume at the old byte offset and run a fragment of the next line. Pass new parameters
through the environment of a new run, or write a new wrapper file; leave the running one untouched until it ends.

## `&` splits the line, `cd` goes with it

`cd X && setsid nohup build & disown; echo done > file` runs `cd X && build` in a background subshell; `echo` runs
in the original directory, so the file lands elsewhere. Use absolute paths after `&`, or start the background job in
a separate call.

## An inner `ssh` swallows the script fed through stdin

`ssh host 'bash -s' < script.sh` makes the script the stdin of the remote shell. Any command in it that reads stdin
takes the rest of the script as its input. `ssh` always reads stdin, so a loop over hosts stops the script silently:

```bash
for h in a b c; do ssh "$h" uptime; done   # the first ssh consumes the lines that follow
echo "section two"                         # never runs, and the exit code is still 0
```

There is no error and the output simply ends early, so it reads as "that section printed nothing". Use `ssh -n` or
`< /dev/null` for inner commands that read stdin, such as `ffmpeg` or `docker exec -i`. Better still, transfer the file
first and run it by path. End a diagnostic script with `echo END` so that a truncated run is visible.

## A command line kept in a string loses its grouping

A shell does not re-parse the result of a variable expansion as quoting. A runner that builds its argument list with `printf %q` into a string and then expands an unquoted `$ARGS` or `$COMMAND` splits a value containing a space into separate words, and the test still passes when no test value had a space. Keep arguments in an array and expand `"${ARGS[@]}"`. A generator that writes one file must not mix `>>` appends with a later `>`: the redirect truncates the file, and the entries appended earlier (for example the checksum of an optional artifact) vanish while the script reports success.

How to find it again: grep generators for `printf %q`, unquoted `$ARGS`/`$COMMAND`, and `>>` followed by `>` to the same target. Verify by running the runner against a fake executable that prints its real argv, and by reading the final manifest of a test run. A green self-check needs an argument with a space and every optional input present; a run without them proves neither.

## A single array expansion can disappear in transit

Repeated command-string quoting across wrappers can corrupt one expansion while assignments and other expansions survive. A `bad array subscript`, an unexpectedly empty status, or a mismatch between the original and the actual command text calls for comparing those bytes before debugging the inner job. Prefer transferring the script as a file and verifying its hash; test the complete wrapper chain with representative array reads and inspect the actual arguments, not only syntax.

For parallel jobs, an alternative is a separate status file per child: write each result to a temporary file and rename it atomically, wait for the children, then validate that every expected result exists and contains a valid exit status. Missing or malformed results mean an incomplete check, not success. On a network filesystem visibility may lag; use a bounded retry with a deadline and report missing results rather than assuming a fixed delay proves completion. File paths themselves must also survive the wrapper unchanged.
