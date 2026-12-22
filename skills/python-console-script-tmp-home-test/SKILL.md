---
name: python-console-script-tmp-home-test
description: "Test a large console Python script whose path constants are captured at import time (H=os.path.expanduser('~'), all state derived from H) without pytest. Use when the script starts with a block of path constants derived from HOME, when stubbing individual constants breaks on every new derived variable, when a default argument binds a path at import, when tests need a rename-race against os.rename, when tests need to verify that the script does not touch the real filesystem, or when a CLI command calls external scripts and must be tested as a real subprocess."
---

# Test a console Python script by redirecting HOME to a temp directory

A script that begins with `H = os.path.expanduser("~")` and derives all paths from `H` at module level cannot be
tested by stubbing individual constants after import: the derived paths are already captured. The reliable approach
is to set `os.environ["HOME"]` to a temporary directory **before** importing the module.

## When this applies

- The script starts with a block: `H = os.path.expanduser("~")`, `STATE = H + "/..."`, `TASKS = STATE + "/..."`.
- There is no pytest; tests are plain `assert` statements.
- Stubbing individual constants after import breaks on every new derived variable.

## Required steps

1. **Set HOME before import.** Create a temp directory, set `os.environ["HOME"] = tmp_dir`, then import the module
   via `importlib.machinery.SourceFileLoader` (the script file may lack a `.py` extension). All derived paths now point
   into `tmp_dir`.

2. **Positive control of path substitution.** Assert that `module.STATE == os.path.join(tmp_dir, "...")` (and
   similarly for other derived constants). Without this assertion, a test could silently read the real filesystem.

3. **Positive control of the effect under test.** Show both directions: the script reports the condition when the
   fixture contains it, and does not report it when the fixture does not.

4. **Stub send/notify functions at module level.** If the script calls a global `send()` or `notify()`
   function, monkeypatch `module.send = lambda *a, **kw: None`. This works without modifying the script
   because the function reference is looked up at call time.

5. **Verify the real state directory.** List files in the state directory before and after the operation. If the
   directory does not exist, print that fact explicitly rather than silently passing.

6. **Restore HOME and clean up in `finally`.** Always restore the original `HOME` and remove the temp directory,
   even if an assertion fails.

On Windows `os.path.expanduser("~")` uses `USERPROFILE`, not `HOME`; set both there.

## How to recognise the pattern

- The script has no `if __name__ == "__main__"` guard around the path constants; they execute at import time.
- Tests that stub individual constants (`module.H = "/tmp/..."`) break when a new derived variable is added.
- The script reads/writes to paths under the user's home directory.
- After import, `module.CONST = tmp` still leaves `git log` or other helpers pointing at the old tree: a default argument `def f(root=CONST)` bound the path at import.

## Default arguments bind the path at import

`def f(root=CONST)` evaluates `CONST` once, when the function object is created. Tests (and any later code) that assign `module.CONST = tmp` do not change the already-bound default. A helper that runs `git log` in `root` then searches the real tree and reports "no data" about the test tree.

Write `def f(root=None): root = CONST if root is None else root` so the global is read at the call. How to recognise it: a test that plants a commit under `tmp` still looks like "no data"; `grep 'root=CONST'` in signatures.

## A rename-race regression without a second process

For a script that uses `os.rename` as a take-lock (often a file without a `.py` suffix, loaded with `SourceFileLoader`):

1. Set HOME and import as above. Positive control: every state path lies inside `tmp`, or the test is touching live data.
2. Replace `module.os` with a proxy: `rename` intercepts, `__getattr__` delegates to the real `os`. On the chosen `src`, `os.remove(src)` and raise `FileNotFoundError(errno.ENOENT, ..., src)` — that is what the filesystem does when a rival already took the name. Replace `glob` with `SimpleNamespace(glob=...)` when the listing must be stale (the entry vanished between glob and read).
3. The handler catches `FileNotFoundError` and then checks `os.path.exists(src)`. Cover both branches: rival took it (source gone → skip) and destination directory missing while the source is intact (error out). Rights: `chmod` the destination to `r-x` and `pytest.raises(PermissionError)`, skipped when `os.geteuid() == 0`.
4. Show the test red on the old version of the script and green on the new one. See [mutation-control-for-regression-tests](../mutation-control-for-regression-tests/SKILL.md).

## Testing CLI commands that call external scripts

When the tool under test is a CLI command that invokes external scripts (notification delivery, deployment), testing by importing the module with monkeypatch is fragile: it skips argument parsing, exit-code
handling, and the real invocation path. A more reliable approach is to run the CLI as a real subprocess with
HOME redirected to a temp directory and a substitute script file at the expected path.

### When this applies

- The CLI command calls an external script (e.g., `notify.py`, `report.py`) that lives at a known path
  under HOME.
- The test needs to verify real exit codes (SystemExit with a string = code 1, non-zero on delivery failure),
  stderr output, log writes, and text escaping in the payload.
- The live state of the real service must not be touched.

### Required steps

1. **Set HOME to a temp directory before subprocess.** Create a temp directory, set `os.environ["HOME"] = tmp_dir`
   in the test, then invoke the CLI via `subprocess.run(["python3", cli_path, ...], env={**os.environ, "HOME": tmp_dir})`.
   The CLI process inherits the temp HOME and resolves all paths into it.

2. **Place a substitute script at the expected path.** Write a minimal script file at the path where the CLI
   expects to find the external script (e.g., `tmp_dir / ".tool" / "notify.py"`). The substitute
   script writes its arguments to a file next to itself and exits with a chosen code. This verifies that the
   CLI invokes the script with the correct arguments and handles its exit code.

3. **Verify exit code, stderr, and log.** Assert that the CLI exits with the expected code, that stderr
   contains the expected reason on failure, and that the log file (also under tmp HOME) contains the
   expected entry. This catches errors in argument escaping, exit-code translation, and log writes.

4. **Positive control of state directory.** Snapshot the live state directory (e.g., the file count of a queue directory)
   before and after the subprocess run. The substitute script should not change the live state; only the
   CLI's log writes should differ.

5. **Positive control of failure scenario.** Run a second scenario where the substitute script exits with a
   failure code. Compare the log and the number of payloads before/after, so that "refusal before
   delivery" does not depend on scenario ordering.

6. **Restore HOME and clean up in `finally`.** Always restore the original HOME and remove the temp directory,
   even if an assertion fails.

### How to recognise the pattern

- The CLI command invokes an external script by path (not by import).
- Tests that import the CLI module and monkeypatch its functions skip argument parsing and exit-code handling.
- The test needs to verify the real invocation path, including exit codes and stderr.

## A script loaded from a bare copy fails on sibling modules

The same standalone-load pattern breaks when the script file is taken out of its repository directory — for
example an old revision extracted with `git show <commit>:path/to/script > "$tmp/script"` to run a negative
control against the previous version, where `tmp=$(mktemp -d)` (or `tempfile.mkdtemp()` / `TemporaryDirectory`
from Python) gives an unpredictable private directory. Never extract into a predictable shared path like
`/tmp/old_script`: a symlink planted there by another local user redirects the `>` operator and truncates
whatever file it points at. If the script loads companion modules from its own directory at import
time (`spec_from_file_location("mod", dir + "/mod.py")` followed by `exec_module`), the load dies with
`FileNotFoundError` naming the sibling module in the temp directory: the companion file sits next to the
script in the repository but was not extracted.

Extract every companion module from the **same commit**, under the exact name the script expects (if the module
was renamed across revisions, save the file from that commit under the name the script of that commit imports).
Only then does `SourceFileLoader` + `exec_module` run the pure functions of the old revision — normalisation and
validation checks in the original case — without side effects on the live data or working copies.

How to recognise: any standalone load of the script outside its repository directory fails inside
`exec_module` with `FileNotFoundError` naming a module file that is not the script itself — the sibling is
missing, the loader is fine.
