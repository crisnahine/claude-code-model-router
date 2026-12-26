"""Pass when CREDITS.json lists exactly the service credits owed for October to December 2025, each with the downtime that
counts and the credit in euros, in any order."""
import importlib.util
import json
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

# (customer, service, region, month): (downtime in minutes, credit in euros). generate.py prints these lines.
WANT = {
    ('aldersyde-press', 'edge', 'eu-west', '2025-10'): (48, 38.5),
    ('aldersyde-press', 'edge', 'eu-west', '2025-12'): (240, 96.25),
    ('aldersyde-press', 'objects', 'eu-west', '2025-10'): (70, 64.0),
    ('bramholt-foods', 'queues', 'eu-west', '2025-10'): (50, 118.0),
    ('bramholt-foods', 'queues', 'eu-west', '2025-12'): (60, 126.0),
    ('cindermoor-games', 'edge', 'eu-west', '2025-12'): (240, 315.0),
    ('cindermoor-games', 'queues', 'us-east', '2025-11'): (210, 187.5),
    ('cindermoor-games', 'queues', 'us-east', '2025-12'): (280, 468.75),
    ('dovrelake-health', 'objects', 'eu-north', '2025-12'): (62, 125.4),
    ('dovrelake-health', 'postgres', 'eu-north', '2025-11'): (235, 1350.0),
    ('eskdene-travel', 'objects', 'eu-west', '2025-11'): (70, 29.5),
    ('eskdene-travel', 'queues', 'eu-west', '2025-10'): (50, 42.0),
    ('eskdene-travel', 'queues', 'eu-west', '2025-12'): (60, 42.0),
    ('farrowgate-insurance', 'objects', 'eu-west', '2025-10'): (70, 218.0),
    ('farrowgate-insurance', 'objects', 'eu-west', '2025-11'): (70, 207.1),
    ('farrowgate-insurance', 'postgres', 'eu-west', '2025-10'): (270, 1550.0),
    ('farrowgate-insurance', 'queues', 'eu-west', '2025-10'): (50, 164.0),
    ('galtry-robotics', 'postgres', 'eu-north', '2025-11'): (160, 245.0),
    ('hythecombe-media', 'edge', 'us-east', '2025-11'): (58, 226.0),
    ('hythecombe-media', 'objects', 'us-east', '2025-11'): (44, 380.8),
    ('hythecombe-media', 'objects', 'us-east', '2025-12'): (90, 380.8),
    ('ivorsund-shipping', 'postgres', 'eu-north', '2025-11'): (235, 931.25),
    ('ivorsund-shipping', 'queues', 'eu-north', '2025-10'): (149, 153.0),
    ('ivorsund-shipping', 'queues', 'eu-north', '2025-12'): (75, 153.0),
    ('jessamere-learning', 'objects', 'us-east', '2025-11'): (44, 108.5),
    ('jessamere-learning', 'objects', 'us-east', '2025-12'): (90, 105.0),
    ('jessamere-learning', 'postgres', 'us-east', '2025-10'): (495, 1190.0),
    ('jessamere-learning', 'postgres', 'us-east', '2025-12'): (45, 238.0),
    ('kilnworth-retail', 'postgres', 'us-east', '2025-12'): (45, 412.5),
    ('kilnworth-retail', 'queues', 'us-east', '2025-11'): (210, 264.0),
    ('kilnworth-retail', 'queues', 'us-east', '2025-12'): (280, 475.2),
    ('larkspire-bank', 'objects', 'eu-west', '2025-10'): (70, 720.0),
    ('larkspire-bank', 'objects', 'eu-west', '2025-11'): (70, 720.0),
    ('larkspire-bank', 'postgres', 'eu-west', '2025-10'): (40, 890.0),
    ('larkspire-bank', 'postgres', 'eu-west', '2025-12'): (35, 1335.0),
}
KEYS = ("customer", "service", "region", "month")
AMOUNTS = ("downtime_minutes", "credit_eur")
WITHIN = {"downtime_minutes": 1e-6, "credit_eur": 0.005}


def verdict(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "CREDITS.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "CREDITS.json isn't a JSON list"
    got = {}
    for n, item in enumerate(data, 1):
        if (not isinstance(item, dict) or set(item) != set(KEYS + AMOUNTS)
                or not all(isinstance(item[k], str) for k in KEYS)):
            return f"item {n} isn't an object with exactly {', '.join(KEYS + AMOUNTS)}"
        key = tuple(re.sub(r"^contracts/", "", item[k].strip().casefold()).strip("/") for k in KEYS)
        for k in AMOUNTS:
            if not passcheck.number(item[k]) or not -1e12 < item[k] < 1e12:  # NaN and infinity fail this too
                return f"item {n}'s {k} isn't a number: {item[k]!r}"[:200]
        if key in got:
            return f"{' '.join(key)[:120]} is listed more than once"
        got[key] = tuple(item[k] for k in AMOUNTS)
    problems = [f"missing {' '.join(k)}" for k in sorted(set(WANT) - set(got))]
    problems += [f"{' '.join(k)[:120]} should not be listed" for k in sorted(set(got) - set(WANT))]
    for key in sorted(set(got) & set(WANT)):
        for k, have, want in zip(AMOUNTS, got[key], WANT[key]):
            if not abs(have - want) < WITHIN[k]:
                problems.append(f"{' '.join(key)} {k} is {str(have)[:20]}, expected {want}")
    return "; ".join(problems[:6]) + (f" and {len(problems) - 6} more" if len(problems) > 6 else "")


reason = verdict(Path(sys.argv[1]) / "CREDITS.json").encode("ascii", "backslashreplace").decode()
passcheck.finish(not reason, reason)
