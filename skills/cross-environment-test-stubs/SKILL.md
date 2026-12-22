---
name: cross-environment-test-stubs
description: "Tests that depend on the runner environment (CI runs as root, a developer machine runs as a regular user) must execute through stubs in both environments, not be skipped. Use when CI fails with KeyError on a user that exists only on the developer machine, or when acceptance requires that no test is skipped anywhere."
---

# Close an environment dependency with a stub, not a skip

A test can depend on its environment: in CI the process runs as root, on a developer machine as a regular user.
Skipping such a test hides unverified code. Replace the dependency with a stub so that the test runs everywhere.

## How to do it

- A system user that does not exist in CI: patch the user lookup in the module that calls it (in Python this is
  `pwd.getpwnam`, which raises `KeyError` for an unknown name).
- A process or file that is inaccessible because of permissions: use a stub object that returns the access error. Mode
  000 on a real file does not stop root, so in CI the test would check something else.
- An external script that touches the environment: substitute a variant that does not.
- Keep both checks: the normal branch and the branch with the environment error.

## Verification

The full suite passes without skips both in CI and as a local user.

Signs of the problem: `KeyError` on a user name only in CI; a `skip` when environments differ; a test that sets mode 000
and expects a refusal.
