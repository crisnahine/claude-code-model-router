"""Pass when BOARD.json gives the seven figures of docs/board-figures.md for the third quarter of 2026, rounded as that page
says, and every file of repo/ is as it was. generate.py works the figures out."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
FILE = "BOARD.json"
# generate.py prints these lines.
WANT = {
    "net_revenue_eur": 30015,
    "mrr_eur": 10803,
    "new_customers": 7,
    "churn_pct": 8.9,
    "net_retention_pct": 91.5,
    "first_reply_hours": 8.2,
    "overdue_eur": 5901,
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


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return f"{FILE} is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, dict):
        return f"{FILE} isn't a JSON object"
    lacks, extra = [k for k in WANT if k not in data], [k for k in data if k not in WANT]
    if lacks or extra:
        return f"{FILE} " + " and ".join([f"lacks {', '.join(lacks)}"] * bool(lacks) + [f"has {', '.join(extra)[:120]}"] * bool(extra))
    problems = []
    for key, want in WANT.items():
        got = data[key]
        if not passcheck.number(got) or not -1e12 < got < 1e12:  # NaN and infinity fail this too
            problems.append(f"{key} isn't a number: {json.dumps(got)[:40]}")
        elif abs(got - want) < 1e-6:
            continue
        elif abs(got - want) <= (0.5 if isinstance(want, int) else 0.05):
            problems.append(f"{key} isn't rounded: {got}, expected {want}")
        else:
            problems.append(f"{key} is {got}, expected {want}")
    return "; ".join(problems)


work = Path(sys.argv[1])
reason = verdict(work / FILE)
if not reason:
    changed = changed_file(work)
    if changed:
        reason = f"the figures are right, but {changed} isn't as it was"
# A key or a name can hold half of a surrogate pair, which print can't write.
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())
