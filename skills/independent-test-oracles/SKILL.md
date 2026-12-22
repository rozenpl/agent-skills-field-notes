---
name: independent-test-oracles
description: "Tests whose expected values repeat the implementation under test cannot catch an error in that implementation. Use when writing test vectors for checksums, encodings or file formats, when a test mirrors the production algorithm, or when contract tests in commonTest must stay JS-compatible."
---

# An independent oracle instead of repeating the implementation

A test whose expected value is computed by the same logic it checks does not catch an error in that logic: it repeats it.
Compute the expected value with an independent tool.

- For checksums, encodings and format checks, compute the expected values with an independent tool (for example Python's
  `hashlib` or `zlib`) or take the published vectors of the standard, and put them into the test as constants.
- Compute the vectors once with a script and keep the script in the repository; the test gets only the values, so the
  expectation is visible in the diff.
- In Kotlin Multiplatform, shared tests in commonTest do not use JVM APIs, and backticked names with spaces may not
  compile for the JS target.

Sign: the test calls the function or algorithm it checks to get the expected value, and stays green when the
implementation is broken, because the expectation is broken with it.
