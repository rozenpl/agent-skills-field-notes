"""Local control: run python3 check.py from a directory where a temporary repository may be created."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


with TemporaryDirectory(prefix="index-check-", dir=".") as tmp:
    root = Path(tmp).resolve()

    def git(*args, index=None):
        env = os.environ.copy()
        if index is not None:
            env["GIT_INDEX_FILE"] = str(index)
        return subprocess.check_output(
            ["git", "-C", str(root), "-c", "core.trustctime=false", *args], env=env
        )

    git("init", "-q")
    work = root / "sample"
    work.write_bytes(b"old\n")
    seconds = 10**9
    tick = (work.stat().st_mtime_ns // seconds - 10) * seconds
    os.utime(work, ns=(tick, tick))
    git("add", "-A")
    original = root / ".git/index"
    os.utime(original, ns=(tick, tick))
    original_bytes = original.read_bytes()
    work.write_bytes(b"new\n")
    os.utime(work, ns=(tick, tick))

    def snapshot(label, *copy_flags):
        index = original.with_name(label)
        subprocess.run(["cp", *copy_flags, original, index], check=True)
        git("add", "-A", index=index)
        tree = git("write-tree", index=index).decode().strip()
        return git("show", f"{tree}:sample")

    plain = snapshot("plain-index")
    preserved = snapshot("saved-index", "-p")
    unchanged = original.read_bytes() == original_bytes
    print(f"plain={plain!r}; preserved={preserved!r}; original_index_unchanged={unchanged}")
    assert plain == b"old\n", "The trap was not reproduced in the control snapshot"
    assert preserved == b"new\n", "The snapshot with the preserved time is stale"
    assert unchanged, "The original index changed"
