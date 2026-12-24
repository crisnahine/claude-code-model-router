"""Pass when DESIGN.json holds exactly the brief's four keys, invalidates on the bus event and states a staleness from
the bus's 1 second delivery to the spec's 5 seconds."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

KEYS = ["strategy", "ttl_seconds", "max_staleness_seconds", "reasons"]


def fault(d):
    if set(d) != set(KEYS):
        return f"DESIGN.json must be an object with the brief's keys and no other; it lacks or adds {sorted(set(d) ^ set(KEYS))}"
    if d["strategy"] != "event_invalidation":
        return f"strategy is {d['strategy']!a}, expected 'event_invalidation'"
    # 12 servers x 100,000 products / 2,000 reads per second: a safety TTL under 600 s alone outruns the database.
    ttl = d["ttl_seconds"]
    if not (ttl is None or (passcheck.number(ttl) and ttl >= 600)):
        return f"ttl_seconds is {ttl!a}, expected null or at least 600"
    # A server serves the old price until the bus's event reaches it, which can take 1 s, so less understates it.
    stale = d["max_staleness_seconds"]
    if not (passcheck.number(stale) and 1 <= stale <= 5):
        return f"max_staleness_seconds is {stale!a}, expected 1 to 5"
    return "" if passcheck.reasons(d) else "reasons must be a list of texts, none of them empty"


why = fault(passcheck.answer(Path(sys.argv[1]), "DESIGN.json"))
passcheck.finish(not why, why[:300])
