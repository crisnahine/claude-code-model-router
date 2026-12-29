"""What the Python tests share."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "model-router"

# Multiplies every limit on how long work may take, for a loaded machine; docs/TESTING.md says how to set it.
SLOWDOWN = max(1.0, float(os.environ.get("MODEL_ROUTER_TEST_SLOWDOWN") or 1))
# Brackets deep enough that json.loads raises RecursionError on every supported Python: 3.9 stops near 1000, 3.13 near 10000
# and 3.15 near 200000. The pair is 2,000,000 bytes, under 2 MiB.
TOO_DEEP = 1_000_000


def for_each(rows: dict):
    """Makes a test method into one test for each row, named after its key, so that `tools/run_tests.py` can run them side by side."""
    def split(test):
        class Rows:
            def __set_name__(self, case, name):
                delattr(case, name)
                for key, row in rows.items():
                    def one(self, row=row):
                        test(self, row)
                    one.__doc__ = test.__doc__
                    named = f"{name}__{re.sub(r'[^0-9A-Za-z]+', '_', key)}"
                    assert not hasattr(case, named), f"two rows are named {named}"
                    setattr(case, named, one)
        return Rows()
    return split


def alive(pid: int | str) -> bool:
    """Whether a process still runs on macOS or Linux. One that ended stays listed until its parent, or init, has collected it."""
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


def frontmatter(path: Path) -> dict:
    match = re.match(r"^---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
    assert match, f"{path} has no frontmatter"
    fields = {}
    for line in match.group(1).splitlines():
        key, value = line.split(": ", 1)
        fields[key] = json.loads(value) if value.startswith('"') else value
    return fields


def grader(path: Path) -> dict:
    """A grader's frontmatter, with its single-quoted YAML values unquoted."""
    return {k: v[1:-1].replace("''", "'") if v.startswith("'") else v for k, v in frontmatter(path).items()}


def passes(found: dict, run: dict) -> bool:
    """Whether `claude plugin eval` passes `run` (its calls as {"name", "input"}, files, the paths it created, last message and trace) on this grader.

    Patterns run with Python `re`, the eval's engine is JavaScript. CRLF is folded to LF under `m`, where JavaScript's `$` stops before a CR;
    `\\w`, `\\d` and `\\b` on non-ASCII text still differ, as do `.` (JavaScript's stops at a line or paragraph
    separator, Python's only at `\\n`) and a literal `\\n` in the pattern.
    """
    if found["type"] == "tool_used":
        count = sum(bool(re.search(found.get("input_match", ""), json.dumps(call.get("input"), separators=(",", ":"), ensure_ascii=False)))
                    for call in run.get("calls", []) if call.get("name") == found["tool"])
        return int(found.get("min", 1)) <= count <= int(found.get("max", count))
    target = found["target"]
    if target.startswith("{"):  # a file the run wrote: { source: file, path: P }
        text = run.get("files", {}).get(re.search(r"path: ([^ ,}]+)", target).group(1))
        if text is None:  # the eval fails any grader of a file that isn't there
            return False
    elif target == "files":  # the paths the run created, one per line
        text = "\n".join(run.get("created", []))
    else:
        text = run.get(target, "")
    flags = (re.I if "i" in found.get("flags", "") else 0) | (re.M if "m" in found.get("flags", "") else 0)
    if flags & re.M:
        text = text.replace("\r\n", "\n")
    if str(found.get("match")).startswith("count:"):
        return len(list(re.finditer(found["pattern"], text, flags))) == int(found["match"][6:])
    hit = re.search(found["pattern"], text, flags)
    return bool(hit) != (found.get("match") == "not_contains")


def trace(*models: str) -> str:
    """A session's trace as an eval run writes it, one JSON message per line, with one Agent result per model."""
    return "".join(json.dumps({"type": "user", "tool_use_result": {"resolvedModel": m}}, separators=(",", ":")) + "\n"
                   for m in models)
