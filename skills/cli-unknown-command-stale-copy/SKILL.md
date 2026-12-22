---
name: cli-unknown-command-stale-copy
description: "A CLI answers 'unknown command' with the full command list for a command that its own help lists and whose handler exists in the source: the shell resolved a different (stale or shadowing) copy of the script. First establish what resolved through PATH and why: an intentional wrapper (a sandbox, a policy check) is not bypassed - stop and report; only an accidental stale copy is sidestepped by calling the installed, trusted executable of the same tool by absolute path with the same arguments. Use when a known-good CLI subcommand is rejected while the printed help contains it."
---

# "Unknown command" from a CLI that lists the command in its own help

## Recognition

The CLI rejects a subcommand as unknown and prints the whole list of supported commands - and the rejected
command is right there in the list. The handler exists in the source, the syntax is correct, and the same
command worked before or works for others.

This combination means the problem is not the arguments and not the command itself: the binary or script that
actually ran is not the one you are looking at. A stale copy, a shadowing entry earlier in PATH, or a wrapper
that resolves to another installation answers with its own - older or different - command table.

## What works

First establish what resolved through PATH and why, before bypassing anything:

1. Identify the file that actually ran (`command -v <name>`, `type -a <name>`) and compare it with the
   installed executable of the same tool - the one whose source prints that help text.
2. Decide whether the shadowing entry is an intentional wrapper. A wrapper placed there on purpose - for
   example a sandbox or a policy check - is part of the environment's controls. **Do not bypass it.** Stop and report: the direct call would evade exactly what the wrapper is
   there to enforce.
3. Only if the shadowing copy is accidental - a stale leftover, a duplicate installation, a PATH ordering
   mistake - invoke the installed executable by its absolute path with the identical arguments. The command
   then runs normally; every following step is unchanged. The bypass concerns only how the tool is invoked,
   not what the command does.

The target of the absolute-path call must be the installed, trusted copy of the same tool - not a lookalike
script found somewhere on disk. When in doubt which copy is authoritative, treat that as a finding to
report, not as freedom to pick one.

## What not to do

- Do not edit the command table or the handler in the source you inspected: that source is not what executed.
- Do not fiddle with argument spelling: the command is listed in the help, the spelling is already right.
- Do not "fix" PATH or delete the shadowing copy as part of an unrelated task: record the observation and
  report it; repairing the environment is a separate decision.

## Why

The diagnostic value is in the contradiction: a help list is generated from the command table of the running
binary. When one table seems to both list and reject the same command, the likely explanation is that two copies are
involved: one printed the help, another handled the call. Confirm it with `type -a` before acting on it.
