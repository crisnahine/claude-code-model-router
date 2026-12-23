"""What the Python tests share."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "model-router"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

HAIKU = "claude-haiku-5-5"
# Multiplies every limit on how long work may take, for a loaded machine; docs/TESTING.md says how to set it.
SLOWDOWN = max(1.0, float(os.environ.get("MODEL_ROUTER_TEST_SLOWDOWN") or 1))
# Brackets deep enough that json.loads raises RecursionError on every supported Python: 3.9 stops near 1000, 3.13 near 10000
# and 3.15 near 200000. The pair is 2,000,000 bytes, under 2 MiB.
TOO_DEEP = 1_000_000


def frontmatter(path: Path) -> dict:
    match = re.match(r"^---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
    assert match, f"{path} has no frontmatter"
    fields = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            value = value.strip()
            fields[key.strip()] = json.loads(value) if value.startswith('"') else value
    return fields


def grader(path: Path) -> dict:
    """A grader's frontmatter, with its single-quoted YAML values unquoted."""
    return {k: v[1:-1].replace("''", "'") if v.startswith("'") else v for k, v in frontmatter(path).items()}


def passes(found: dict, run: dict) -> bool:
    """Whether `claude plugin eval` passes `run` (its calls as {"name", "input"}, files, last message and trace) on this grader.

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
        text = run.get("files", {}).get(re.search(r"path: ([^ ,}]+)", target).group(1), "")
    else:
        text = run.get(target, "")
    flags = (re.I if "i" in found.get("flags", "") else 0) | (re.M if "m" in found.get("flags", "") else 0)
    if flags & re.M:
        text = text.replace("\r\n", "\n")
    if str(found.get("match")).startswith("count:"):
        return len(list(re.finditer(found["pattern"], text, flags))) == int(found["match"][6:])
    hit = re.search(found["pattern"], text, flags)
    return bool(hit) != (found.get("match") == "not_contains")


class FakeProc:
    """A Popen that hangs where `hangs` says: a hung call raises TimeoutExpired until it is killed (or forever)."""
    calls: list = []
    hangs: set = set()
    stubborn = False

    def __init__(self, argv, **kwargs):
        self.argv, self.kwargs, self.pid, self.returncode, self.killed = argv, kwargs, 4242, 0, False
        self.kind = "version" if "--version" in argv else "session"
        self.timeouts = []
        self.calls.append(self)

    def communicate(self, input=None, timeout=None):
        self.timeouts.append(timeout)
        if self.kind in self.hangs and (self.stubborn or not self.killed):
            raise subprocess.TimeoutExpired(self.argv, timeout, output=b"partial", stderr=None)
        return ("2.1.357 (Claude Code)" if self.kind == "version" and not self.killed else ""), ""

    def kill(self):
        self.killed = True
