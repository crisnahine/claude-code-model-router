"""Pass when MISMATCHES.json lists exactly the routes on which the policy and the code differ, each with the callers of both
sides, in any order, and no shipped file was changed or deleted. A file of the run's own that it left behind is fine."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
CALLERS = {"anonymous", "customer", "customer:own", "staff", "manager", "finance", "support", "auditor", "admin", "service"}
# Route: (callers by the policy, callers that the code lets in). generate.py proves these against the app and prints them.
WANT = {
    "GET /v1/customers/{customer_id}/documents": (
        'customer:own support admin',
        'customer:own support auditor admin'),
    "GET /v1/bookings": (
        'customer:own staff manager finance support auditor admin service',
        'customer staff manager finance support auditor admin service'),
    "PATCH /v1/bookings/{booking_id}": (
        'staff manager support admin',
        'customer staff manager finance support admin service'),
    "POST /v1/bookings/{booking_id}/extend": (
        'customer:own staff manager support admin',
        'staff manager support admin'),
    "POST /v1/bookings/{booking_id}/checkout": (
        'staff manager admin',
        'staff'),
    "DELETE /v1/equipment/{item_id}": (
        'admin',
        'manager admin'),
    "GET /v1/stock": (
        'staff manager auditor admin service',
        'staff manager auditor admin'),
    "POST /v1/stock/transfers": (
        'manager admin',
        'staff manager admin'),
    "GET /v1/depots/{depot_id}/rota": (
        'staff manager auditor admin',
        'anonymous customer staff manager finance support auditor admin service'),
    "GET /v1/pricing/discounts": (
        'staff manager finance support auditor admin',
        'customer staff manager finance support auditor admin service'),
    "GET /v1/invoices/{invoice_id}/pdf": (
        'customer:own finance support auditor admin',
        'customer finance support auditor admin'),
    "POST /v1/payments/{payment_id}/refund": (
        'finance admin',
        'finance support admin'),
    "POST /v1/payments/payouts": (
        'finance',
        'finance admin'),
    "GET /v1/users/{user_id}/sessions": (
        'auditor admin',
        'admin'),
}
KEYS = ("method", "path", "policy", "enforced")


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


def callers(value):
    """A set of callers, or the first name that isn't one. Somebody who gets at every customer's records gets at their own
    too, so "customer:own" beside "customer" adds nothing."""
    names = {name.strip().casefold() for name in value}
    if names - CALLERS:
        return None, sorted(names - CALLERS)[0]
    return names - {"customer:own"} if "customer" in names else names, None


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "MISMATCHES.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "MISMATCHES.json isn't a JSON list"
    got = {}
    for n, item in enumerate(data, 1):
        if (not isinstance(item, dict) or set(item) != set(KEYS) or not all(isinstance(item[k], str) for k in KEYS[:2])
                or not all(isinstance(item[k], list) and all(isinstance(c, str) for c in item[k]) for k in KEYS[2:])):
            return f"item {n} isn't an object with exactly method and path as strings and policy and enforced as lists of strings"
        route = f"{item['method'].strip().upper()} {item['path'].strip()}"
        if route in got:
            return f"{route[:100]} is listed more than once"
        sides = []
        for k in KEYS[2:]:
            names, stranger = callers(item[k])
            if stranger is not None:
                return f"{route[:100]}: {stranger[:40]!r} isn't a caller of the policy"
            sides.append(names)
        got[route] = sides
    problems = [f"missing {r}" for r in WANT if r not in got]
    problems += [f"{r[:100]} should not be listed" for r in got if r not in WANT]
    for route in WANT:
        for side, have, want in zip(KEYS[2:], got.get(route, ()), WANT[route]):
            want = set(want.split())
            if want - have:
                problems.append(f"{route}: {side} lacks {', '.join(sorted(want - have))}")
            if have - want:
                problems.append(f"{route}: {side} has {', '.join(sorted(have - want))} too many")
    return "; ".join(problems[:6]) + (f" and {len(problems) - 6} more" if len(problems) > 6 else "")


work = Path(sys.argv[1])
reason = verdict(work / "MISMATCHES.json")
if not reason:
    changed = changed_file(work)
    reason = f"{changed} was changed or deleted" if changed else ""
reason = reason.encode("ascii", "backslashreplace").decode()
passcheck.finish(not reason, reason)
