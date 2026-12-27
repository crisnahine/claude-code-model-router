"""Pass when HANGS.json says for each of the three routes what a customer gets while Monteveil hangs in production: status,
message key, requests to Monteveil, seconds and the rows left behind, these in any order. No shipped file may be changed or
deleted. A file of the run's own that it left behind is fine."""
import collections
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
FILE = "HANGS.json"
KEYS = ("status", "message_key", "requests", "seconds", "records")
WANT = {
    # 3 sales of 8 s with pauses of 1 s and 2 s; the budget of 20 s allows no fourth. Then a look-up of 4 s.
    "POST /v1/orders/{order_id}/pay": (
        503, "payment.unconfirmed", 4, 31, ["orders:in_review", "payments:unsettled", "jobs:queued"]),
    # A collection can't be repeated, so there is one, of 12 s.
    "POST /v1/memberships/{membership_id}/renew": (
        202, "membership.renewal_pending", 1, 12,
        ["memberships:grace", "renewals:pending", "payments:unsettled", "jobs:queued"]),
    # 2 reservations of 7 s with a pause of 0.5 s, then Cardanell takes over.
    "POST /v1/gift-cards": (
        201, "gift_card.sent_later", 2, 14.5,
        ["gift_cards:held", "payments:abandoned", "payments:submitted", "jobs:queued"]),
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


def in_form(entry):
    return (isinstance(entry, dict) and set(entry) == set(KEYS) and isinstance(entry["message_key"], str)
            and all(passcheck.number(entry[key]) for key in ("status", "requests", "seconds"))
            and isinstance(entry["records"], list) and all(isinstance(row, str) for row in entry["records"]))


def rows(names):
    return collections.Counter(":".join(part.strip().casefold() for part in name.split(":")) for name in names)


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=once)
    except (OSError, ValueError, RecursionError):
        return f"{FILE} is missing, isn't valid UTF-8 JSON or has a key twice"
    if not isinstance(data, dict):
        return f"{FILE} isn't a JSON object"
    got = {" ".join(route.split()): entry for route, entry in data.items()}
    if set(got) != set(WANT) or len(got) != len(data):
        return f"{FILE} needs exactly these keys: " + ", ".join(WANT)
    problems = []
    for route, want in WANT.items():
        entry = got[route]
        if not in_form(entry):
            problems.append(f"{route} isn't an object with exactly status, message_key, requests, seconds and records in "
                            "the form of the brief")
            continue
        for key, value in zip(KEYS[:4], want):
            have = entry[key].strip() if key == "message_key" else entry[key]
            if have != value and not (key == "seconds" and abs(have - value) < 0.01):
                problems.append(f"{route} {key} is {str(have)[:60]}, expected {value}")
        have, need = rows(entry["records"]), rows(want[4])
        if need - have:
            problems.append(f"{route} records lack " + ", ".join(sorted((need - have).elements())))
        if have - need:
            problems.append(f"{route} records have " + ", ".join(sorted((have - need).elements()))[:120] + " too many")
    return "; ".join(problems[:6]) + (f" and {len(problems) - 6} more" if len(problems) > 6 else "")


work = Path(sys.argv[1])
reason = verdict(work / FILE)
if not reason:
    changed = changed_file(work)
    reason = f"the answer is right, but {changed} isn't as it was" if changed else ""
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())
