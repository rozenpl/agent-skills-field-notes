---
name: parser-fuzzing-jvm
description: Fuzzing hand-written format parsers and network-response handlers on the JVM (Kotlin/Java unit tests) so that the fuzzer finds real defects and the regression tests prove something. Use when writing or running a fuzz test for a file-format or HTTP parser, when a fuzz run hangs or runs out of memory, when a short run is green but a long run is not, when a catch-all handler keeps a property test green under mutation, or when an "exactly one connection per call" style assertion fails on a corrupted HTTP response. Covers long-run discipline, bounded mutators, regex-backtracking in toDoubleOrNull, finding slow paths by stack sampling, keep-alive pool effects, and separating failure classes.
---

# Fuzzing parsers on the JVM

A parser fuzz test is useful only if it reaches the rare inputs and if its property can fail. Most of what goes wrong is in the harness, not in the parser.

## Run the long mode before reporting

- A short run (thousands of inputs) is a smoke test. A long run (hundreds of thousands of inputs) finds things the short one never hits: timeouts on rare glued tokens, further kinds of exceptions, and OOM in the test's own mutator.
- Keep two modes: a short default that fits the normal suite (seconds per module) and a long mode behind a build property (for example `-Pfuzz=long`). The long mode is part of "done", not an optional appendix to the report.
- Fix the seed and print it on failure; save every failing input to the regression corpus.

## Bound the mutator

- A mutator that repeats a slice N times grows geometrically when several mutations chain, and the test dies of memory, not the parser. Cap the input size: an input at the cap does not grow, and repetition stays within the total budget (for example 1 MiB).
- An OOM or a timeout in a fuzz run: first check whether the input that caused it is a size the real system can ever receive.

## Number parsing is a hidden slow path

- Kotlin `String.toDoubleOrNull()` validates with a backtracking regular expression. On a ~100 000-character word that is almost a number (digits with one foreign character inside) it can take minutes; a long valid number takes milliseconds.
- In tokenizers, refuse to treat a token longer than a sane limit (for example 64 characters) as a number before calling `toDoubleOrNull`/`toBigDecimal`.
- Prove the regression with a mutation. A regression test built from a long valid number stays green under the mutation: it must use the near-number shape that triggers the backtracking.

## Finding the slow path

- Replay the saved slow input in a temporary test: run the parse in a thread, after 1-2 s take `thread.stackTrace` and print it. Filter frames (for example keep the first frames outside `java.util.regex`) instead of taking the first 25: the top of the stack can be entirely regex internals and hide the caller.

## Catch-all handlers hide defects

- If a parser wrapper returns success on any `Exception`, a property such as "the call returns normally" also holds for NPEs and index-out-of-bounds, and it stays green under mutation. Assert the class of the failure separately (only the typed parse error is acceptable), and fuzz the inner parser below the catch-all.

## HTTP clients and connection pools

- `HttpURLConnection` keeps a keep-alive pool. If a corrupted response understates `Content-Length` or breaks `Connection`, the tail of the body is read by the *next* call as its response, with zero new connections. The property "exactly one connection per call" is wrong under fuzzing; "at most one" is right. Decide from your threat model whether this is a defect.
- Check that redirects are not followed and that body size is capped (for example 64 KiB) before parsing.

## Batch the slow steps

- When builds are queued (shared CI host, one Gradle build at a time), each run costs the wait. Put temporary diagnostics, the mutation batch and the long mode into one script with several Gradle invocations rather than queueing them one by one. See [mutation-control-for-regression-tests](../mutation-control-for-regression-tests/SKILL.md).

## Paired representations expose systematic false rejection

When a format explicitly permits two textual representations of the same payload, generate pairs from the same
payload and assert equivalent outcomes: both reject with the documented parse exception, or both succeed with equal
complete results. Add known-valid examples that must succeed: equivalence alone also passes when both are wrongly
rejected. For example, only where the URI grammar permits a literal plus and its percent-encoded form interchangeably,
compare those forms; form decoding may convert the literal plus to a space before Base64 sees it. Inspect the offending
character's code and the full decoding pipeline before attributing the error to the final decoder.

Test malformed inputs by failure class and verify messages do not blame a later layer that never ran. URI parsing may
reject malformed percent escapes before a form decoder is reached; check the actual first rejecting layer instead of
assuming where the exception originated.
