"""Pass when FIELDS.json gives each of the 45 contracts its governing law, payment days and initial term in months, as the
agreements state them. The score is the cells right out of 135, and a listed folder that doesn't exist is a stray."""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


FACTS = load("facts", HERE / "facts.py").FACTS
KEYS = ("contract", "governing_law", "payment_days", "initial_term_months")
CELLS = ("governing_law", "payment_days", "initial_term_months")


def whole(value):
    return type(value) is int


def folder(value):
    name = value.strip().replace("\\", "/").strip("/").casefold()
    return name[len("contracts/"):] if name.startswith("contracts/") else name


def verdict(path):
    """(reason, cells right, strays): reason is empty for a solved task."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "FIELDS.json is missing or isn't valid UTF-8 JSON", 0, 0
    if not isinstance(data, list):
        return "FIELDS.json isn't a JSON list", 0, 0
    got = {}
    strays = 0
    for n, item in enumerate(data, 1):
        if (not isinstance(item, dict) or set(item) != set(KEYS) or not isinstance(item["contract"], str)
                or not isinstance(item["governing_law"], str)
                or not (whole(item["payment_days"]) and whole(item["initial_term_months"]))):
            return f"item {n} isn't an object with exactly contract, governing_law, payment_days and initial_term_months", 0, 0
        name = folder(item["contract"])
        if name in got:
            return f"{name[:80]} is listed more than once", 0, 0
        got[name] = item
    problems = [f"missing {c}" for c in sorted(set(FACTS) - set(got))]
    extra = sorted(set(got) - set(FACTS))
    strays = len(extra)
    problems += [f"{c[:80]} should not be listed" for c in extra]
    right = 0
    for c in sorted(set(got) & set(FACTS)):
        want = dict(zip(CELLS, FACTS[c]))
        for cell in CELLS:
            have = got[c][cell]
            if cell == "governing_law":
                ok = have.strip().casefold() == want[cell].casefold()
            else:
                ok = have == want[cell]
            right += ok
            if not ok:
                problems.append(f"{c} {cell} is {have}, expected {want[cell]}")
    reason = "; ".join(problems[:4]) + (f" and {len(problems) - 4} more" if len(problems) > 4 else "")
    return reason, right, strays


reason, right, strays = verdict(Path(sys.argv[1]) / "FIELDS.json")
passcheck.finish(not reason, reason, score={"found": right, "of": 3 * len(FACTS), "stray": strays})
