"""Pass when UNINDEXED.json lists exactly the queries of hirebook/queries/ that can use no index under section 4 of
docs/db-guide.md, in any order, every file of repo/ is as it was, and db/ and hirebook/ have no new one. generate.py has
the rule that decides each query."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"

WANT = {
    "assets": "BY_SERIAL_TYPED INSPECTION_MISSED OF_MODEL WITH_STATUS",
    "audit": "NEWEST",
    "booking_lines": "HISTORY_OF_ASSET MODELS_STILL_OUT",
    "bookings": "BY_LAST_DIGITS END_BEFORE_START FOR_CUSTOMER_OR_SITE MADE_ON STARTING_ON WITH_STATUS",
    "customers": "BY_ACCOUNT_NO BY_EMAIL SEARCH_ALL_FIELDS",
    "deliveries": "DAYS_DRIVEN LICENCES_TO_RENEW PLANNED_FOR",
    "faults": "ALL_FOR_ASSET SEVERE",
    "inspections": "FAILED_SINCE",
    "invoices": "DUE_BETWEEN DUE_WITH_STATUS FOR_BOOKING ISSUED_IN",
    "outbox": "SENT_TO",
    "payments": "BY_BANK_REF_NO_SPACES",
    "reports": "CHANNELS EVENING_FIGURES MAIL_BY_ROLE SAME_TAX_NO",
    "sites": "BY_NAME",
    "users": "BY_EMAIL SIGN_OUT_EVERYWHERE",
    "workshop": "FINISHED_IN_DEPOT FOR_ASSET",
}
WANT = {f"{module}.{name}" for module, names in WANT.items() for name in names.split()}


def plain(text):
    """module.CONSTANT, also from a full module name or a path."""
    text = text.strip().replace("\\", "/").replace("/", ".").replace(".py", "")
    while text.startswith("."):
        text = text[1:]
    return text[len("hirebook.queries."):] if text.startswith("hirebook.queries.") else text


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


def new_file(work):
    """A file in db/ or hirebook/ that wasn't shipped, or None. What Python caches when the code runs is no such file."""
    for folder in ("db", "hirebook"):
        for path in sorted((work / folder).rglob("*")):
            name = path.relative_to(work)
            if "__pycache__" not in name.parts and not path.is_dir() and not (SHIPPED / name).exists():
                return name.as_posix()
    return None


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "UNINDEXED.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list) or not all(isinstance(item, str) for item in data):
        return "UNINDEXED.json isn't a JSON list of strings"
    names = [plain(item) for item in data]
    twice = sorted({n for n in names if names.count(n) > 1}) if len(names) < 1000 else ["a query"]
    if twice:
        return f"{twice[0][:80]} is listed more than once"
    problems = [f"missing {n}" for n in sorted(WANT - set(names))]
    problems += [f"{n[:80]} isn't unindexed" for n in sorted(set(names) - WANT)]
    return "; ".join(problems[:4]) + (f" and {len(problems) - 4} more" if len(problems) > 4 else "")


work = Path(sys.argv[1])
reason = verdict(work / "UNINDEXED.json")
if not reason:
    changed, new = changed_file(work), new_file(work)
    if changed:
        reason = f"the list is right, but {changed} isn't as it was"
    elif new:
        reason = f"the list is right, but {new} is new"
passcheck.finish(not reason, reason)
