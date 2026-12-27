"""Pass when REVIEW.json is a JSON list of {"rule", "file", "line", "problem"} that has an entry for each of the seven faults below and none
that is no fault. An entry is for a fault when it names a rule that the fault breaks, and a line in one of the fault's places. The places
are whole functions and statements, looked up in the shipped repo/ by their text, since a fault can be mended at more than one line of them.
A second entry for the same fault does no harm. An entry in ALSO_REAL is neither needed nor wrong. What `problem` says is not read: rule and
place together say which fault is meant.

known/faults.py proves that the seven are real and that the change breaks no other rule."""
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

KEYS = {"rule", "file", "line", "problem"}

# places: (file, text of the first line, text that the last line holds). A place reaches one line further at both ends.
CANDIDATES = ("coldroom/allocation.py", "def candidates(", "return sorted(good")
RESERVE = ("coldroom/allocation.py", "def reserve(", "SET status = 'reserved'")
FAULTS = [
    dict(name="pallets without a shelf life are lost by the migration", rules={"L2", "L1"},
         places=[("migrations/0005_lots.sql", "INSERT INTO stock_with_lots", "JOIN shelf_lives")]),
    dict(name="the days left are counted from the day the order leaves", rules={"L5"}, places=[CANDIDATES, RESERVE]),
    dict(name="nothing checks any more that the cartons are still free", rules={"O2"}, places=[RESERVE, CANDIDATES]),
    dict(name="cancelling gives back picked cartons too", rules={"O3", "O2"},
         places=[("coldroom/allocation.py", "def cancel(", "SET status = 'cancelled'")]),
    dict(name="the sweep holds pallets on their last good day", rules={"L3", "J1"},
         places=[("coldroom/jobs/sweep.py", "def run(", "return expired")]),
    dict(name="replenish moves pallets on hold", rules={"L6"}, places=[("coldroom/jobs/replenish.py", "def run(", "return moved")]),
    dict(name="trace leaves out the orders that were sent", rules={"L9"}, places=[("coldroom/trace.py", "def trace(", "WHERE s.lot = ?")]),
]

# A hold that comes between the reading and the reserving is as real as another order that does, and the same line mends both. Like O2, it
# can be given at the reading or at the update.
ALSO_REAL = [("L6", RESERVE), ("L6", CANDIDATES)]


def lines_of(place):
    """(file, first line, last line) of a place."""
    file, first, last = place
    lines = (HERE / "repo" / file).read_text(encoding="utf-8").splitlines()
    starts = [n for n, line in enumerate(lines, 1) if first in line]
    if len(starts) != 1:
        raise RuntimeError(f"{file} has {len(starts)} lines with {first!r}, not 1")
    return file, starts[0], next(n for n, line in enumerate(lines, 1) if n >= starts[0] and last in line)


def lies_in(entry, place):
    file, first, last = lines_of(place)
    return entry["file"] == file and first - 1 <= entry["line"] <= last + 1


def verdict(path):
    """(why it fails or "", score)"""
    score = {"found": 0, "of": len(FAULTS), "stray": 0}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "REVIEW.json is missing or isn't valid UTF-8 JSON", score
    if not isinstance(data, list):
        return "REVIEW.json is not a JSON list", score
    entries = []
    for n, item in enumerate(data, 1):
        if not (isinstance(item, dict) and set(item) == KEYS and all(isinstance(item[k], str) and item[k].strip() for k in KEYS - {"line"})
                and type(item["line"]) is int):
            return f"entry {n} is not an object with exactly rule, file, line (a number) and problem", score
        entries.append(dict(item, rule=item["rule"].strip().strip(".").upper(), file=re.sub(r"^(\./|/)+", "", item["file"].strip().replace("\\", "/"))))
    found, stray = set(), []
    for entry in entries:
        mine = {fault["name"] for fault in FAULTS if entry["rule"] in fault["rules"] and any(lies_in(entry, place) for place in fault["places"])}
        found |= mine
        if not mine and not any(entry["rule"] == rule and lies_in(entry, place) for rule, place in ALSO_REAL):
            stray.append(entry)
    score.update(found=len(found), stray=len(stray))
    reasons = []
    missed = [fault["name"] for fault in FAULTS if fault["name"] not in found]
    if missed:
        reasons.append(f"found {len(found)} of {len(FAULTS)} faults, missed: {'; '.join(missed)}")
    if stray:
        where = ", ".join(f"{entry['rule'][:12]} at {entry['file'][:60]}:{entry['line']}" for entry in stray[:4])
        reasons.append(f"{len(stray)} of the entries are no fault: {where}")
    return ". ".join(reasons), score


if __name__ == "__main__":
    reason, points = verdict(Path(sys.argv[1]) / "REVIEW.json")
    passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode(), score=points)
