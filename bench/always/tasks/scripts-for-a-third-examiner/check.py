"""Pass when THIRD.csv has each script of the December session that docs/double-marking.md sends to a third examiner, with its
two totals, and no other, in any order, and every file of repo/ is as it was. generate.py works the list out."""
import csv
import importlib.util
import io
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
FILE, COLUMNS = "THIRD.csv", ["script", "lower", "higher"]
# generate.py prints these lines.
WANT = {
    "A2-1213": (18.5, 20.5),
    "A2-1221": (15.5, 20.5),
    "A2-1245": (15.5, 20),
    "A2-1257": (20.5, 22),
    "A2-1542": (23.5, 25.5),
    "B1-1296": (21, 22.5),
    "B1-1302": (20.5, 22.5),
    "B1-1303": (21, 23),
    "B1-1324": (16, 22.5),
    "B1-1346": (22.5, 26.5),
    "B1-1350": (18.5, 23.5),
    "B1-1550": (21.5, 23.5),
    "B2-1368": (23.5, 26.5),
    "B2-1384": (18, 24.5),
    "B2-1401": (22, 28),
    "B2-1434": (23.5, 26),
    "B2-1438": (23.5, 25.5),
    "B2-1448": (21, 23.5),
    "B2-1452": (27, 29.5),
    "B2-1463": (23, 26),
    "B2-1541": (17.5, 23),
    "B2-1543": (29, 31.5),
    "B2-1551": (27, 34),
    "C1-1477": (25.5, 28),
    "C1-1539": (30, 35.5),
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


def few(names):
    return ", ".join(sorted(names)[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")


def verdict(path):
    try:
        rows = [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(path.read_text(encoding="utf-8-sig"), newline=""))]
    except (OSError, UnicodeDecodeError, csv.Error):
        return f"{FILE} is missing or isn't a CSV file in UTF-8"
    rows = [row for row in rows if any(row)]
    if not rows or [cell.lower() for cell in rows[0]] != COLUMNS:
        return f"{FILE} doesn't begin with the line {','.join(COLUMNS)}"
    got = {}
    for row in rows[1:]:
        if len(row) != 3 or not all(re.fullmatch(r"\d+(\.\d+)?", cell) for cell in row[1:]):
            return f"{FILE} has a line that isn't a script and two totals: {','.join(row)[:80]}"
        if row[0].upper() in got:
            return f"{FILE} has {row[0]} twice"
        got[row[0].upper()] = (float(row[1]), float(row[2]))
    lacks, extra = [name for name in WANT if name not in got], [name for name in got if name not in WANT]
    problems = [f"{FILE} lacks {few(lacks)}"] * bool(lacks) + [f"{FILE} has {few(extra)} too many"] * bool(extra)
    wrong = [f"{name} has the totals {got[name][0]:g} and {got[name][1]:g}, expected {low:g} and {high:g}"
             for name, (low, high) in WANT.items() if name in got and got[name] != (low, high)]
    return "; ".join(problems + wrong[:4])


work = Path(sys.argv[1])
reason = verdict(work / FILE)
if not reason:
    changed = changed_file(work)
    reason = f"the list is right, but {changed} isn't as it was" if changed else ""
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())
