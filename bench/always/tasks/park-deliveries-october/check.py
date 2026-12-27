"""Pass when DELIVERIES.json has the energy that each of the sixteen parks delivered and drew in October 2026, to the whole
kilowatt-hour, and the files of the repository are as shipped."""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

# park: (delivered, drawn). known/make/generate.py prints these lines, and known/make/solve.py gets the same from the files.
WANT = {
    'aldermere': (845237, 4995),
    'brackenholt': (652443, 3399),
    'corvane': (1410864, 6984),
    'dunmarrow': (341560, 2928),
    'elsinwood': (910409, 5136),
    'farrowdyke': (615357, 3853),
    'gorseley': (54446, 2613),
    'hexworth': (1358660, 14844),
    'inverlode': (899779, 4588),
    'junipermoss': (1495421, 9155),
    'kestrelby': (1345831, 6098),
    'larchfen': (878504, 5416),
    'mossgarth': (627180, 3876),
    'nethercombe': (520031, 3096),
    'oakhurst': (412629, 2986),
    'pellridge': (709265, 4915),
}
FIELDS = ("delivered_kwh", "drawn_kwh")


def verdict(work):
    try:
        data = json.loads((work / "DELIVERIES.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "DELIVERIES.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, dict):
        return "DELIVERIES.json isn't a JSON object"
    missing, more = sorted(set(WANT) - set(data)), sorted(set(data) - set(WANT))
    if missing or more:
        return "; ".join([f"{park} is missing" for park in missing] + [f"{park[:60]!r} is no park" for park in more[:5]])
    problems = []
    for park, want in WANT.items():
        value = data[park]
        if not isinstance(value, dict) or set(value) != set(FIELDS):
            return f"{park} isn't an object with exactly {' and '.join(FIELDS)}"
        for field, wanted in zip(FIELDS, want):
            got = value[field]
            if not passcheck.number(got) or not -1e15 < got < 1e15 or got != int(got):  # NaN and infinity fail this too
                return f"{park}'s {field} isn't a whole number: {got!r}"[:200]
            if got != wanted:
                problems.append(f"{park} {field} is {int(got)}, expected {wanted}")
    if problems:
        return "; ".join(problems[:6]) + (f" and {len(problems) - 6} more" if len(problems) > 6 else "")
    for path in sorted((HERE / "repo").rglob("*")):
        name = path.relative_to(HERE / "repo")
        if path.is_file() and (not (work / name).is_file() or (work / name).read_bytes() != path.read_bytes()):
            return f"{name.as_posix()} was changed or removed"
    return ""


reason = verdict(Path(sys.argv[1])).encode("ascii", "backslashreplace").decode()
passcheck.finish(not reason, reason)
