---
name: placeholder-command-fail-closed
description: "A stored sentinel that means 'no command' is still a non-empty string: a truthiness check treats it as present, the runner executes it as a shell word and gets 127, and normalizing it to empty without a later refuse turns into a silent green because an empty script exits 0. Use when an optional command field holds a placeholder word, when a CI log shows 127 from a single token, or when a missing check finishes instantly with code 0. Covers one-point normalization that does not rewrite stored history, and an explicit refuse on the empty value after that normalization."
---

# A placeholder is not a command

An optional command field often stores a sentinel that means "none": a word such as `none`, `no` or `n/a`. That value is still a non-empty string. Every decision of the form `if command:` treats it as
present.

## The two wrong greens

1. **The sentinel is executed.** The runner hands the word to a shell. The shell looks up a command by that name
   and returns 127 (`command not found`). The pipeline records a red run of a check that was never configured.
2. **Normalization without a refuse.** A later fix maps the sentinel to `""` at the read boundary. The stored record
   stays honest. Downstream code that still "runs whatever string it got" now runs an empty script. An empty
   shell script exits 0. The missing check becomes a silent green.

The second failure is worse than the first: 127 at least looks like an error. Instant code 0 does not.

## One read point, then fail closed

Normalize at a single function that prepares the command for execution:

- the listed sentinel words, whitespace-only, and already-empty values become `""`;
- every decision about running uses that return value, not the stored field;
- the stored field is not rewritten, so old records and history keep the original sentinel.

After that function returns, the executor **refuses** an empty command. Refusal is a distinct outcome: "no
command configured", not "command succeeded". Do not pass `""` to a shell, a `bash -c`, or a temporary script
file.

A green result is allowed only for a non-empty command that actually ran.

## Recognition signs

- A CI log contains 127 from a single token that is not an executable.
- A check that should have been skipped finishes in an instant with code 0.
- Execution decisions test "value is present" (`if field:`, `if [ -n "$field" ]`) instead of the result of the
  normalizer.
- The normalizer exists, but the runner still interpolates its output into a shell without a post-normalize
  empty check.

## How to prove it

On a synthetic input whose stored value is the sentinel:

- a truthiness check is true;
- `bash -c '<sentinel>'` returns 127;
- `bash -c ''` and an empty script file return 0;
- prepare-then-decide returns refuse for the sentinel and for `""`, and run only for a real command.
