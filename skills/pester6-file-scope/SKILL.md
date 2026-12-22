---
name: pester6-file-scope
description: "Writing Pester 5 or 6 tests whose helpers, paths, or $script: state sit at file top, where `It` blocks cannot see them. Use when Pester reports a variable has not been set, a helper is not found, or assertions hit the wrong file; when migrating tests between Pester versions; or when a file-top $script: path works interactively but fails inside It. Put setup in BeforeAll."
---

# Pester file scope

Seen with Pester 6.2.0: a file-level `$script:FileLevel` and `function Get-Helper` were not visible in `It`; the same names set in a root `BeforeAll` were. Under `Set-StrictMode` this shows as "variable has not been set" or command not found; without it `$script:Path` is `$null` and assertions hit the wrong file.

This may not be new in version 6, and the versions were not compared side by side. The Pester 5 documentation already asks for the same structure: code outside `BeforeAll`, `BeforeEach` and `It` runs during discovery, and its variables should not be relied on in the run phase. The structure below is right for both.

A related trap: `-Skip` conditions are evaluated during discovery, before `BeforeAll`, so what they need belongs in `BeforeDiscovery` or at file top. Do not reuse such a value inside `It`. See [powershell-silent-wrong-results](../powershell-silent-wrong-results/SKILL.md) for that case and for gating on `TotalCount`.

## Steps

1. Put paths, fixtures, and helper functions in a file-level `BeforeAll`, not above `Describe`.

```powershell
BeforeAll {
    $script:RepoRoot = Split-Path -Parent $PSScriptRoot
    $script:ScriptPath = Join-Path $script:RepoRoot 'src/Thing.ps1'
    function New-TheFixture { ... }
}

Describe 'x' {
    It 'sees the path' { Test-Path -LiteralPath $script:ScriptPath | Should -BeTrue }
    It 'calls the helper' { New-TheFixture | Should -Not -BeNullOrEmpty }
}
```

2. Probe once with the Pester version you run: a file-top `$script:x = 'file'` read from `It` must be `'file'`. If it is unset, move that assignment into `BeforeAll` before writing more tests.

3. Keep the runner gating `TotalCount -eq 0` as well as failures so a discovery miss is not green.

## Why

Top-level code of the file runs in the discovery phase, separately from the run phase. Helpers and paths at the top of the file look shared and raise nothing at parse time; they are simply not there when the assertion runs.
