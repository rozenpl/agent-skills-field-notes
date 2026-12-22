---
name: pytest-standalone-script-exit5
description: "A standalone Python check script exits with code 5 (no tests ran) under pytest although plain `python3 script.py` is green. Use when an acceptance check is run through pytest on a file that has no test_ functions, and when triaging an unexpected pytest exit 5."
---

# pytest exit 5 on a standalone script is "no tests collected", not a failure

A self-contained check script with a `main()` and `sys.exit(main())` runs green as `python3 script.py`, but
`python3 -m pytest script.py` collects zero test items and exits with code 5 (`no tests ran`). The logic did not
fail; pytest simply found nothing to execute. Exit 5 is distinct from exit 1 (test failures), so the two must not be
reported as the same event.

## Recognize it

- The script's own output shows the checks passed, yet the wrapper reports failure with code 5.
- `pytest --collect-only script.py` lists zero items.

## Fix when the acceptance runs through pytest

Keep the script runnable both ways by adding a one-line wrapper at the end:

```python
def test_main():
    assert main() == 0
```

Now `python3 -m pytest script.py` executes the real checks as one test, and `python3 script.py` still works for a
direct run.

## Fix when the acceptance runs the script directly

Conversely, if the acceptance command is `python3 script.py`, a green `pytest` run of the same file proves nothing:
pytest may report "1 passed" for the wrapper while the direct-run path (argument parsing, exit code) was never
exercised. Match the verification command to the acceptance command.
