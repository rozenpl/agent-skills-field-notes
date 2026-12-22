---
name: powershell-windows-single-file-test-pack
description: "Pack several PowerShell scripts and Pester files into one UTF-8 BOM bundle for a Windows runner that copies and executes a single .ps1. Use when local Invoke-Pester is green but the remote Windows job reports a sibling file missing or 0 tests, when the runner help says copy-and-run one file, or when the same tests must run on Windows PowerShell 5.1 and PowerShell 7."
---

# One-file pack for a Windows Pester runner

A runner that copies a single `.ps1` to the test machine cannot see neighboring test helpers. The local run is green; the remote run is "file not found" or `0 tests`. That is a packaging gap, not a test defect.

## What to ship

Build one bundle file:

1. Save it as UTF-8 **with BOM**. Windows PowerShell 5.1 otherwise misreads non-ASCII and Pester can discover 0 tests. See [powershell-silent-wrong-results](../powershell-silent-wrong-results/SKILL.md).
2. Embed each sibling script as Base64 in the bundle (text in, bytes out).
3. On the test machine, write those bytes with `[IO.File]::WriteAllBytes` into a new, uniquely named directory under TEMP. Do not rely on the runner's working directory for the unpacked files.
4. Change directory to `$env:SystemRoot` so relative paths cannot accidentally see the author's machine layout.
5. Start the `Test-*.ps1` in a **nested process of the same executable**: `& (Get-Process -Id $PID).Path -NoProfile -File <unpacked-test>`. That is how you learn whether you are on 5.1 or 7, instead of mixing the host and the nested engine.

## What to read back

From the nested run, capture engine version, `TotalCount`, `FailedCount`, and that non-ASCII source still round-trips with the BOM. Gate on `TotalCount -gt 0` as well as failures: zero tests with exit 0 is "could not check".

## Recognition

Local launcher green, remote "no such file" / 0 tests, runner contract is copy-and-execute one file.

## Why

The test machine only receives the file the runner copies. Helpers next to that file on the author's machine were never transferred. Unpacking bytes yourself, then launching a nested process of the same engine, makes the missing-file class of failure visible as a pack problem and keeps 5.1 versus 7 honest.
