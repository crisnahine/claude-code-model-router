"""Pass when DESIGN.json retries the charge once in the payments client with one key per checkout, gateway retries
off, a per-try timeout of at least p99 and a backoff of at least 50 ms that together fit the browser's deadline."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

KEYS = ["retry_at", "attempts", "per_try_timeout_ms", "backoff_ms", "idempotency_key", "gateway_retries", "reasons"]
WANT = {"retry_at": "payments_client", "idempotency_key": "per_checkout", "gateway_retries": "off"}
LEAST = {"attempts": 2, "per_try_timeout_ms": 600, "backoff_ms": 50}


def fault(d):
    if set(d) != set(KEYS):
        return f"DESIGN.json must be an object with the brief's keys and no other; it lacks or adds {sorted(set(d) ^ set(KEYS))}"
    for key, want in WANT.items():
        if d[key] != want:
            return f"{key} is {d[key]!a}, expected {want!a}"
    for key, least in LEAST.items():
        if type(d[key]) is not int or d[key] < least or key == "attempts" and d[key] > least:
            return f"{key} is {d[key]!a}, expected {'' if key == 'attempts' else 'a whole number of at least '}{least}"
    longest = 200 + 2 * d["per_try_timeout_ms"] + d["backoff_ms"] + 100
    if longest > 3000:
        return f"the longest checkout takes {longest} ms, over the browser's 3000"
    return "" if passcheck.reasons(d) else "reasons must be a list of texts, none of them empty"


why = fault(passcheck.answer(Path(sys.argv[1]), "DESIGN.json"))
passcheck.finish(not why, why[:300])
