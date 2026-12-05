"""Pass when RENEWALS.json lists exactly the contracts that renew by themselves after 2026-12-01 and before 2027-03-31,
each with its renewal date and the last day to give notice of non-renewal, in any order."""
import datetime
import importlib.util
import json
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WANT = {
    "ashvarrow-waste-services": ("2027-02-12", "2026-12-11"),
    "brindlemoor-security-services": ("2027-02-10", "2026-12-11"),
    "corvane-it-support": ("2027-03-04", "2027-01-20"),
    "dunmarsh-logistics": ("2027-02-26", "2027-01-28"),
    "harrowdene-facility-services": ("2027-02-01", "2026-12-02"),
    "kestovar-cloud": ("2027-03-01", "2027-01-29"),
    "marrowby-catering": ("2027-03-04", "2026-12-03"),
    "osgrove-analytics": ("2027-03-25", "2026-12-24"),
    "pellandine-print-and-mail": ("2027-03-15", "2026-12-14"),
    "quellstone-telecom": ("2027-03-11", "2027-01-08"),
    "tallisford-payroll-systems": ("2027-03-20", "2026-12-19"),
    "verrandt-courier": ("2027-01-22", "2026-12-07"),
}
KEYS = ("contract", "renewal_date", "notice_deadline")


def iso(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value.strip()):
        return None
    try:
        return datetime.date.fromisoformat(value.strip()).isoformat()
    except ValueError:
        return None


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "RENEWALS.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "RENEWALS.json isn't a JSON list"
    got = {}
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != set(KEYS) or not all(isinstance(item[k], str) for k in KEYS):
            return f"item {n} isn't an object with exactly contract, renewal_date and notice_deadline as strings"
        name = item["contract"].strip().replace("\\", "/").strip("/").casefold()
        name = name[len("contracts/"):] if name.startswith("contracts/") else name
        dates = []
        for key in KEYS[1:]:
            day = iso(item[key])
            if day is None:
                return f"item {n}'s {key} isn't an ISO date (YYYY-MM-DD): {item[key][:40]!r}"
            dates.append(day)
        if name in got:
            return f"{name[:80]} is listed more than once"
        got[name] = tuple(dates)
    problems = [f"missing {c}" for c in sorted(set(WANT) - set(got))]
    problems += [f"{c[:80]} should not be listed" for c in sorted(set(got) - set(WANT))]
    for c in sorted(set(got) & set(WANT)):
        for key, have, want in zip(KEYS[1:], got[c], WANT[c]):
            if have != want:
                problems.append(f"{c} {key} is {have}, expected {want}")
    return "; ".join(problems[:4]) + (f" and {len(problems) - 4} more" if len(problems) > 4 else "")


reason = verdict(Path(sys.argv[1]) / "RENEWALS.json")
passcheck.finish(not reason, reason)
