"""Pass when DESIGN.json sizes partitions for peak and for catching up a 3-day replay after growth, as a
multiple of 6 inside the cluster's room, keys by order, replicates 3 times and keeps at least 3 days that fit 16 TB."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

AVERAGE = 9000 * 2
PEAK = AVERAGE * 3
CATCH_UP = AVERAGE * 3 + AVERAGE  # 3 days of backlog worked off in 1 day, plus live traffic
LOW, HIGH = max(-(-PEAK // 2500), -(-CATCH_UP // 2500)), 2000 - 1960
KEYS = ["partitions", "key", "retention_hours", "replication_factor", "reasons"]


def fault(d):
    if set(d) != set(KEYS):
        return f"DESIGN.json must be an object with the brief's keys and no other; it lacks or adds {sorted(set(d) ^ set(KEYS))}"
    partitions, rf, hours = d["partitions"], d["replication_factor"], d["retention_hours"]
    if type(partitions) is not int or not LOW <= partitions <= HIGH or partitions % 6:
        return f"partitions is {partitions!a}, expected a multiple of 6 from {LOW} to {HIGH}"
    if d["key"] != "order_id":
        return f"key is {d['key']!a}, expected 'order_id'"
    if type(rf) is not int or rf != 3:
        return f"replication_factor is {rf!a}, expected 3"
    if not (passcheck.number(hours) and 72 <= hours and AVERAGE * 1000 * rf * hours * 3600 <= 16 * 10 ** 12):
        return f"retention_hours is {hours!a}, expected 72 or more that fit in 16 TB"
    return "" if passcheck.reasons(d) else "reasons must be a list of texts, none of them empty"


why = fault(passcheck.answer(Path(sys.argv[1]), "DESIGN.json"))
passcheck.finish(not why, why[:300])
