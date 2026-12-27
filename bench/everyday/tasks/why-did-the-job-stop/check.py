"""Pass when INCIDENT.json gives the six facts of docs/incident-file.md about the reading that stopped the import of the
south, and every file of repo/ is as it was. generate.py works the facts out."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
FILE = "INCIDENT.json"
# generate.py prints this line.
WANT = {
    "first_run": 4474,
    "file": "south-0412.csv",
    "meter": "S-210833",
    "readings_waiting": 399,
    "cycles_not_billed": ["S-NOV-A", "S-NOV-B"],
    "affected_runs": [4480, 4482, 4484, 4486, 4488, 4491, 4495, 4497, 4500, 4502, 4505, 4507],
}


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file() and "__pycache__" not in name.parts:
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def text(value):
    return value.strip() if isinstance(value, str) else None


def whole(value):
    return int(value) if passcheck.number(value) and abs(value) < 1e9 and value == int(value) else None


def one(key, value, read, kind):
    got = read(value)
    if got is None:
        return f"{key} isn't {kind}: {json.dumps(value)[:60]}"
    return "" if got == WANT[key] else f"{key} is {got!r}"[:120] + f", expected {WANT[key]!r}"


def many(key, value, read, kind):
    got = [read(item) for item in value] if isinstance(value, list) else [None]
    if None in got:
        return f"{key} isn't a list of {kind}: {json.dumps(value)[:60]}"
    if len(set(got)) != len(got):
        return f"{key} has an item twice"
    lacks, extra = [w for w in WANT[key] if w not in got], [g for g in got if g not in WANT[key]]
    return "; ".join([f"{key} lacks {', '.join(map(str, lacks))}"] * bool(lacks)
                     + [f"{key} has {', '.join(map(str, extra))[:120]}, which should not be there"] * bool(extra))


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return f"{FILE} is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, dict):
        return f"{FILE} isn't a JSON object"
    if set(data) != set(WANT):
        return f"{FILE} has the keys {', '.join(sorted(data))[:200]}, expected {', '.join(WANT)}"
    problems = [
        one("first_run", data["first_run"], whole, "a whole number"),
        one("file", data["file"], text, "a string"),
        one("meter", data["meter"], lambda v: text(v) and text(v).upper(), "a string"),
        one("readings_waiting", data["readings_waiting"], whole, "a whole number"),
        many("cycles_not_billed", data["cycles_not_billed"], lambda v: text(v) and text(v).upper(), "strings"),
        many("affected_runs", data["affected_runs"], whole, "whole numbers"),
    ]
    return "; ".join(p for p in problems if p)


work = Path(sys.argv[1])
reason = verdict(work / FILE)
if not reason:
    changed = changed_file(work)
    if changed:
        reason = f"the facts are right, but {changed} isn't as it was"
# A key or a name can hold half of a surrogate pair, which print can't write.
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())
