"""Pass when STATUSES.json says which statuses no registration can get any more in production, which ones it never leaves, and
from which it can still end up as refunded, in any order, and every file of repo/ is as it was. explore.py works the
three lists out by running the code."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
FILE = "STATUSES.json"
# explore.py prints these lists.
WANT = {
    "unused": {"on_hold", "papers_in", "pre_registered"},
    "final": {"certified", "merged", "refunded", "rejected"},
    "refund_possible": {"absent", "confirmed", "draft", "excused", "expired", "offered", "payment_due", "refund_due", "refund_failed",
                        "sat", "submitted", "transferred", "waitlisted", "withdrawn"},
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


def once(pairs):
    """A JSON object that names a key twice could hold two guesses."""
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("a key is there twice")
    return dict(pairs)


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=once)
    except (OSError, ValueError, RecursionError):
        return f"{FILE} is missing, isn't valid UTF-8 JSON or has a key twice"
    if not isinstance(data, dict) or set(data) != set(WANT):
        return f"{FILE} needs exactly these keys: " + ", ".join(WANT)
    problems = []
    for key, want in WANT.items():
        if not isinstance(data[key], list) or not all(isinstance(one, str) for one in data[key]):
            problems.append(f"{key} isn't a list of texts")
            continue
        got = {one.strip().lower() for one in data[key]}
        if want - got:
            problems.append(f"{key} lacks {', '.join(sorted(want - got))}")
        if got - want:
            problems.append(f"{key} has {', '.join(sorted(got - want))[:200]} too many")
    return "; ".join(problems)


work = Path(sys.argv[1])
reason = verdict(work / FILE)
if not reason:
    changed = changed_file(work)
    reason = f"the lists are right, but {changed} isn't as it was" if changed else ""
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())
