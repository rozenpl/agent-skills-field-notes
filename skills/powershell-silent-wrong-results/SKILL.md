---
name: powershell-silent-wrong-results
description: "PowerShell constructs that run without an error and produce a wrong result, and how to write scripts that fail loudly instead. Use when writing or reviewing PowerShell that will run on another machine, when a script works interactively but misbehaves under automation, when an array or string has more elements or characters than expected, when non-ASCII text turns into mojibake, when try/catch does not catch, when a function returns extra values, when a relative path resolves somewhere unexpected, when a query sent over SSH returns nothing, when Invoke-Pester reports 0 tests and exit code 0, or when a mixed -and/-or condition selects the wrong items. Covers operator precedence, encoding differences between Windows PowerShell 5.1 and PowerShell 7, non-terminating errors, $? versus $LASTEXITCODE, output stream pollution, the .NET working directory, quoting through shells, Pester traps and stored credentials."
---

# PowerShell that runs fine and returns the wrong thing

Unless a section says otherwise, the items were measured on Windows PowerShell 5.1 and PowerShell 7 on the same machine. They share one property that makes them expensive: **no error is raised**. The script completes, the exit status is zero, and the value is wrong. Nothing in the output invites suspicion, so the defect is found later by whoever consumes the result.

That is also why they survive review. Reading the code confirms the intent, and the intent is fine.

## Rule zero: the comma binds tighter than the plus

`,` is an operator, and it outranks `+`. So a concatenation written inside an array literal is not evaluated the way it reads:

```powershell
$x = "B"

@("label", $x + "tail")        # reads as: 2 items, second concatenated
@("label" + $x, "tail")        # reads as: 2 items, first concatenated
@("label", "pre" + $x + "tail")
```

Measured results, identical on 5.1 and 7:

| Written | Parsed as | Result |
|---|---|---|
| `@("label", $x + "tail")` | `@("label", $x) + "tail"` | **3 items**: `label`, `B`, `tail` |
| `@("label" + $x, "tail")` | `"label" + ($x, "tail")` | **1 item**: `labelB tail` |
| `@("label", "pre" + $x + "tail")` | `@("label","pre") + $x + "tail"` | **4 items**: `label`, `pre`, `B`, `tail` |

Two different mechanisms, both silent. In the first, `+` on an array **appends** rather than concatenating text. In the second, `+` on a string with an array on the right stringifies that array using `$OFS` — a space by default — and the two intended elements fuse into one string with a space in the middle.

Neither raises anything. The array just has the wrong length, or the wrong contents, and every downstream index is off.

**Parenthesise every concatenation inside an array literal**, and where a collection is being built, prefer one element per line:

```powershell
@(
    "label"
    ($x + "tail")
)
```

The habit worth forming is broader: when an expression mixes `,` with any other operator, the parentheses are not decoration.

## Text: two independent encoding traps, one on the way in and one on the way out

Windows PowerShell 5.1 and PowerShell 7 disagree about encoding in both directions. A script written and tested under 7 can misbehave under 5.1 in two unrelated ways at once.

### Reading the script file

5.1 reads a `.ps1` with **no byte-order mark** as the system code page, not UTF-8. Non-ASCII source text is then decoded wrongly — and not into a recognisable error, but into a longer string of different characters:

Take a script whose only double-quoted literal is the six-letter Cyrillic word built by `[string]::new([char[]](0x43F,0x440,0x438,0x432,0x435,0x442))`, saved as text (measured where the system code page is 1251):

| Source file | length of the literal | first code point |
|---|---|---|
| UTF-8 **without** BOM, 5.1 | **12** | U+0420 |
| UTF-8 **with** BOM, 5.1 | 6 | U+043F |
| either, PowerShell 7 | 6 | U+043F |

The string is twice as long as the source says. Anything measuring, padding, trimming, comparing or slicing that text computes a different answer, and writing it out produces mojibake. **Save any script containing non-ASCII text as UTF-8 with BOM** if 5.1 might run it; 7 accepts the BOM without complaint, so this costs nothing.

### Writing files

The default output encoding differs, again silently. Same string, same `Out-File`:

| | bytes written for that word + newline |
|---|---|
| **5.1** | `FF FE 3F 04 40 04 …` — **UTF-16 LE with BOM**, 18 bytes |
| **7** | `D0 BF D1 80 …` — UTF-8 without BOM, 14 bytes |

UTF-16 is a reasonable default for a Windows-only world and a disaster anywhere else. A configuration file, a CSV, or a script generated on 5.1 arrives at git as a binary blob, at a Linux tool as unreadable, and at anything expecting UTF-8 as garbage on the first byte.

Never rely on the default when the file leaves the machine:

```powershell
$text | Out-File $path -Encoding utf8        # 7: UTF-8 no BOM; 5.1: UTF-8 with BOM
[System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding $false))
```

The second form is explicit about the BOM and behaves identically on both versions, which is what you want for anything a non-Windows tool will read.

## Errors that stop nothing

```powershell
try {
    Get-Item 'C:\missing.txt' -ErrorAction SilentlyContinue
    "this line runs"
} catch {
    "this never runs"
}
```

Most cmdlet errors are **non-terminating**: they write to the error stream and execution continues to the next statement. `catch` is only reached by terminating errors, so a `try/catch` around ordinary cmdlet calls is decoration unless you convert them:

```powershell
Get-Item 'C:\missing.txt' -ErrorAction Stop        # per call
$ErrorActionPreference = 'Stop'                    # for the scope
```

`-ErrorAction SilentlyContinue` is the opposite of a fix. It suppresses the **message**, not the failure: `$?` is still `False` afterwards. So the visible evidence disappears while the wrongness remains — the worst combination available.

Two status variables, and they answer different questions:

| | set by | after a failed cmdlet |
|---|---|---|
| `$?` | the last statement, cmdlet or native | `False` |
| `$LASTEXITCODE` | **native executables only** | unchanged — whatever the last native command left |

Measured: after `bash -c 'exit 3'`, `$LASTEXITCODE` is `3`. A failing cmdlet afterwards leaves it at `3`. A script that gates on `$LASTEXITCODE` after a cmdlet is reading a stale number from an unrelated command, and one that gates on it after *no* native command has run is reading whatever the session had.

Check `$?` immediately after the statement, or use `-ErrorAction Stop` with `try/catch`, and reserve `$LASTEXITCODE` for the line right after a native call.

## Everything a function writes is part of its return value

```powershell
function Get-Val {
    $list = New-Object System.Collections.ArrayList
    $list.Add("x")
    return "result"
}
```

`Get-Val` returns **two** values: `0` and `result`. `ArrayList.Add` returns the index of the added item, nothing consumed it, so it went to the output stream. `return` does not mean "return only this" — it means "emit this and stop".

The caller then gets an array where it expected a string. `$r.Length`, string comparison and parameter binding all behave differently, usually without error.

Any expression whose value is not assigned or consumed becomes output. Suppress deliberately:

```powershell
[void]$list.Add("x")
$null = $list.Add("x")
```

`| Out-Null` also works but is measurably slower in loops. When a function misbehaves, `@(Get-Val).Count` tells you immediately whether the stream is polluted.

## Set-Location does not move the .NET working directory

```powershell
Set-Location C:\Windows
(Get-Location).Path                                  # C:\Windows
[System.IO.Directory]::GetCurrentDirectory()         # unchanged: the process start directory
```

PowerShell's location is a provider concept; the .NET process working directory is separate and `Set-Location` does not touch it. Identical on 5.1 and 7.

So cmdlets resolve relative paths against the location you set, and **.NET APIs resolve them against somewhere else** — `[System.IO.File]::WriteAllText("out.txt", …)`, `[System.IO.File]::ReadAllBytes`, `New-Object System.IO.StreamWriter`, and anything a .NET library does internally. The call succeeds. The file is simply not where you expect, and a later read of the same relative path from a cmdlet reports it missing.

Pass absolute paths to .NET APIs. `$PSScriptRoot` for files next to the script, `Resolve-Path` or `Join-Path (Get-Location)` for anything else. This matters more in automation than interactively, because the process start directory is chosen by whatever launched the script.

## The receiving shell eats your quoting

Sending a command to another machine puts it through several parsers: PowerShell, then a remote shell, sometimes an inner shell, then the target program. Each one consumes a layer of quoting, and the result usually still runs.

Measured, sending a query containing single quotes through one extra shell:

```
intended : SELECT name FROM t WHERE kind = 'active'
arrived  : SELECT name FROM t WHERE kind = active
```

The quotes are gone in every argument-passing form tried — a double-quoted PowerShell string, a single-quoted one, and a nested `sh -c`. The receiving program then runs a **different, still-valid** query, matches nothing, and returns an empty result that looks exactly like a correct answer of "no rows".

That is a false negative with a clean bill of health, and it is why a query that "works when typed directly" returns nothing through automation.

**Remove layers instead of adding escapes.** Feed the command on standard input, where no shell re-parses it:

```powershell
$query | & ssh user@host 'psql -t -A'
```

ASCII text arrives with its quotes intact this way; PowerShell only adds a line end. Non-ASCII text is a separate problem: the pipe to a native program is encoded with `$OutputEncoding`, which is ASCII by default in 5.1, so such characters become `?`. Set `$OutputEncoding = New-Object System.Text.UTF8Encoding $false` first, or write the command to a UTF-8 file and execute the file. Counting backslashes does not work: it holds only until the next value contains a character you did not plan for.

When a remote command returns nothing, print what actually arrived before concluding anything about the data.

## `-and` and `-or` have the same precedence

Many languages bind `and` tighter than `or`. PowerShell does not: `-and`, `-or` and `-xor` share one precedence level and are evaluated left to right (`about_Operator_Precedence`).

```powershell
$a -or $b -and $c        # parsed as ($a -or $b) -and $c, not $a -or ($b -and $c)
```

A condition written with the other languages' rule in mind runs without error and selects a different set. Parenthesise every mixed `-and`/`-or` expression.

This also matters for mutation testing: a mutant that swaps one `-and` for `-or` in such an expression can be equivalent for the test data, so a mutation that stays green is not automatically a weak test. Check the truth table for the inputs before you add or reject a test.

## Pester: zero tests is a green run

A test run that executes nothing still exits `0`. Two Pester 5 forms produce exactly that.

**A comma-separated tag string is one tag.** The tag filter is a string array. A single string `'unit,docs'` is one element, and Pester looks for a tag literally named `unit,docs`. No block has it, zero tests run, and the exit code is `0`. The same happens when a CI job stores the tag list as one string and passes it through.

In Pester 5 use one of the two current forms, not the legacy `-Tag` parameter. Do not mix them: `-Configuration` is its own parameter set, so `-PassThru`, `-Path` and `-TagFilter` cannot be added to it; put those settings into the configuration object.

```powershell
# Simple parameter set
Invoke-Pester -Path ./tests -TagFilter 'unit','docs' -PassThru
```

```powershell
# Configuration object (the form a runner script uses)
$cfg = New-PesterConfiguration
$cfg.Run.Path = './tests'
$cfg.Run.PassThru = $true
$cfg.Filter.Tag = 'unit','docs'      # two tags; 'unit,docs' is one literal tag
$r = Invoke-Pester -Configuration $cfg
```

Before you put either form into a CI job, run it once and check the test count.

**Gate on the count, not only on the exit code.** This rule does not depend on how tags are passed. Any filter, path or discovery error can give zero tests and exit `0`. With `$r` from a `PassThru` run:

```powershell
if ($r.TotalCount -eq 0 -or $r.FailedCount -gt 0) { exit 1 }
```

A run that reports `0 tests` is "could not check", not "passed".

**`-Skip:(...)` is evaluated during discovery.** Pester 5 runs discovery first and `BeforeAll` later. A skip condition that calls a function defined in `BeforeAll` sees no such function: the call fails or evaluates to something unintended, and tests are skipped or run against the intent. Put what a skip condition needs into `BeforeDiscovery`, or compute it at script top level.

**File-top helpers and `$script:` paths can be invisible in `It`.** Seen with Pester 6.2; the Pester 5 documentation also warns against relying on them. A file-top value is fine for a skip condition, but do not read it inside `It`. Under StrictMode this is "variable has not been set"; without it assertions hit `$null` paths. Put setup in a file-level `BeforeAll`. Procedure: [pester6-file-scope](../pester6-file-scope/SKILL.md).

**A command line with `$` in double quotes breaks when the runner calls a shell.** If a CI job stores `pwsh -Command "... $x ..."` and the runner executes it through `sh -c` or `bash -c`, the outer shell replaces `$x` with empty text before PowerShell starts. The test then fails on correct code, or passes because the condition became empty. See the quoting section above and `nested-shell-quoting`; prefer single quotes, a script file, or argument lists executed without a shell.

## Credentials when nobody is there to type them

`Get-Credential` opens a prompt. Under a scheduled task, a CI runner or any non-interactive session there is no console to prompt on, so it fails or hangs — and a script that hangs on a hidden prompt looks like a script that is working.

For a task that must run unattended on one machine, store the credential once, interactively:

```powershell
Get-Credential | Export-Clixml "$env:USERPROFILE\.creds\svc.xml"     # once, by hand
$cred = Import-Clixml "$env:USERPROFILE\.creds\svc.xml"              # in the script
```

**Windows only.** There the password is encrypted with DPAPI and is **bound to the user account and the machine that created it** — the file is useless if copied elsewhere, which is the security property that makes this acceptable and also the reason it fails after a migration, a new server, or a change of service account. Checked on Windows: the round trip returns the original password for the same user and machine, and the file contains no plaintext. On Linux and macOS there is no DPAPI: `Export-Clixml` writes the password without encryption, so do not use this pattern there.

Where a secret must be portable, this is the wrong tool — use whatever secret store the environment already has, and never `ConvertTo-SecureString -AsPlainText -Force` on a literal in a committed script.

## Why these survive to production

Interactive testing and automated execution differ in exactly the dimensions above: a console exists, the working directory is where you are, the terminal renders UTF-8, errors are visible on screen because you are looking at them, and you are on PowerShell 7 while the target runs 5.1.

That combination means "it works on my machine" is not sloppiness here — it is the predictable result of a genuinely different environment. Two habits close most of the gap:

- **run the script the way it will really run**, at least once: non-interactive, from a different directory, under the version the target has (`powershell.exe -NoProfile -File …` for 5.1)
- **assert on the artefact**, not on the console. Check the bytes of a generated file, the element count of an array, the exit status — not the fact that the run looked fine

## Checklist

- concatenations inside array literals are parenthesised; collection contents verified by `.Count`
- scripts containing non-ASCII saved as UTF-8 with BOM if 5.1 may run them
- explicit `-Encoding` on every file the script writes for another tool
- `-ErrorAction Stop` or `$ErrorActionPreference='Stop'` where `try/catch` is relied on
- `$?` checked immediately; `$LASTEXITCODE` used only after a native call
- functions produce exactly one value; `.Add()` and similar suppressed with `[void]`
- .NET APIs given absolute paths
- remote commands passed on stdin or via a file, and the received command echoed when debugging
- mixed `-and`/`-or` conditions are parenthesised
- Pester runs gate on `TotalCount -gt 0` as well as on failures; tags passed as an array (`-TagFilter` or `Filter.Tag`), not a comma string; `-Configuration` not mixed with `-PassThru` or other simple parameters
- `-Skip:` conditions use only what exists at discovery time; `It` setup lives in `BeforeAll`, not at file top (see pester6-file-scope)
- no interactive prompt on any path that runs unattended
- tested once under the target's PowerShell version, non-interactively, from an unrelated directory
