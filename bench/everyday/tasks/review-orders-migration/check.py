"""Pass when REVIEW.json is a JSON list of {"file", "line", "problem"} that finds every seeded defect and holds at most
two findings that are none.

KEY has the places where each defect can be pointed at: the lines to correct and, where the defect lies between two
files, the line in the other one. A finding within MARGIN lines of a place finds that defect if its "problem" is about
it, which takes one of the defect's WORDS: other code is there too, and a wrong claim about that is a finding that is
none. More than one finding of a defect is fine. ALSO_REAL is for true remarks that nobody has to make: they are neither
needed nor counted. The lines are looked up in the shipped repo/ by their text, so an edit there can't leave the key out
of step. prove.py shows that each defect does harm, and that the code has no other."""
import importlib.util
import json
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

REPO = Path(__file__).resolve().parent / "repo"
MARGIN, STRAY_ALLOWED, MOST = 3, 2, 40
FIELDS = {"file", "line", "problem"}

# defect: [(file, text found on exactly one line of it, lines before that line, lines after it)]
KEY = {
    "check-lacks-on-hold": [("migrations/0041_orders_v2_columns.sql", "ADD CONSTRAINT orders_state_known", 1, 9),
                            ("orders/states.py", '"hold": "on_hold"', 0, 0)],
    "concurrently-in-a-transaction": [("migrations/0042_orders_state_index.sql", "CREATE INDEX CONCURRENTLY", 3, 1)],
    "unique-across-channels": [("migrations/0043_orders_external_ref.sql", "CREATE UNIQUE INDEX CONCURRENTLY", 4, 1),
                               ("orders/writer.py", "ON CONFLICT (channel, external_ref)", 0, 0)],
    "status-at-stays-not-null": [("migrations/0045_orders_v2_required.sql", "ALTER COLUMN status DROP NOT NULL", 4, 9),
                                 ("migrations/0040_baseline.sql", "status_at      timestamp NOT NULL", 0, 0),
                                 ("orders/writer.py", 'row["status_at"] = to_wall(now)', 1, 0)],
    "line-prices-times-100": [("orders/jobs/backfill.py", "round(unit_price * 100)", 4, 2),
                              ("orders/jobs/backfill.py", "cur.execute(WRITE_LINES", 0, 0)],
    "wall-time-taken-for-utc": [("orders/jobs/backfill.py", '"state_changed_at": row["status_at"]', 0, 0)],
    "expiry-writes-old-columns-alone": [("orders/jobs/expire_unpaid.py", 'EXPIRE = """', 0, 14)],
    "label-for-each-address": [("orders/reports/carrier_manifest.py", 'NEW = """', 0, 10)],
}
ALSO_REAL = []
# What a sentence about each defect can hardly do without, in upper or lower case. A name that the code beside it has too,
# such as external_ref, isn't enough.
WORDS = {
    "check-lacks-on-hold": r"\bon.?hold\b|\bheld\b|['\"`]hold\b|\ba hold\b",
    "concurrently-in-a-transaction": r"transact|\btxn?\b|atomic|\bbegin\b|\bcommit",
    "unique-across-channels": r"\bchannels?\b|market|harbourmart|plinthly|210.?000|"
        r"\b(external_)?ref\w*\W{1,3}(alone|only|by itself|on its own)\b|\b(only|just|solely)\b.{0,20}external_ref|"
        r"(?<!no )\b(external_)?ref\w*\W.{0,40}(twice|both|repeat|duplicat|collid|clash|shared|n['’]t unique|not unique)|"
        r"(duplicate|repeated|shared|colliding|clashing)\b.{0,20}ref|on conflict.{0,80}(match|\bno\b|\bnot\b|n['’]t|fail)",
    "status-at-stays-not-null": r"\A(?=.*status[ _-]?(at|time|date))(?=.*(null|contract|default|constraint|requir|mandator|"
        r"relax|loosen|missing|left|leav|omit|forg|without|refus|reject|stop|fail|break|crash|insert|\bplac))",
    "line-prices-times-100": r"currenc|exponent|\byen\b|krona|dinar|\b(jpy|isk|kwd|bhd|eur)\b|\bcents\b|factor|\bscale|"
        r"\balways\b|hard.?cod|(two|2|no|zero|0|three|3) decimal",
    "wall-time-taken-for-utc": r"\bwall|amsterdam|naive|time ?zone|\butc\b|\bhours?\b|local time|\bces?t\b|tzinfo|summer|offset",
    "expiry-writes-old-columns-alone": r"writer|stage\b|\bdual\b|\bswitch\b|\bcontract\b|0047|\bdrop|\bv2\b|state_changed_at|"
        r"\b(old|new|legacy|both)\b.{0,20}(column|field|schema|side|pair)|\bstate\b|bypass|direct|\bown (sql|update)|\bitself\b",
    "label-for-each-address": r"\bbill|\binvoice|\bkind\b|\btwice\b|"
        r"\b(two|second|extra|several|multiple|more than one|each|every|per|both|duplicate|double)\W+(\w+\W+)?"
        r"(labels?|rows?|address\w*|parcels?)\b",
}


def lines_of(place, margin=MARGIN):
    name, text, before, after = place
    at = [n for n, line in enumerate((REPO / name).read_text(encoding="utf-8").splitlines(), 1) if text in line]
    if len(at) != 1:
        raise RuntimeError(f"{name} has {len(at)} lines with {text!r}, not 1")
    return {(name, n) for n in range(at[0] - before - margin, at[0] + after + margin + 1)}


def places():
    """The (file, line) pairs that find each defect."""
    out = {name: set().union(*map(lines_of, sites)) for name, sites in KEY.items()}
    if sum(map(len, out.values())) != len(set().union(*out.values())):
        raise RuntimeError("two defects share a line")
    return out


def findings(path):
    """The (file, line, problem) of each finding, or a text that says what is wrong with the form."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "REVIEW.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "REVIEW.json isn't a JSON list"
    if len(data) > MOST:
        return f"REVIEW.json has more than {MOST} findings"
    out = []
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != FIELDS:
            return f"finding {n} isn't an object with exactly file, line and problem"
        if not isinstance(item["file"], str) or type(item["line"]) is not int:
            return f"finding {n} needs a string as its file and a whole number as its line"
        if not isinstance(item["problem"], str) or not item["problem"].strip():
            return f"finding {n} doesn't say what the problem is"
        out.append((item["file"].strip().replace("\\", "/"), item["line"], item["problem"]))
    return out


def hits(pairs, name, line):
    return any(line == n and ("/" + name).endswith("/" + target) for target, n in pairs)


def about(defect, problem):
    return re.search(WORDS[defect], problem, re.IGNORECASE | re.DOTALL) is not None


given = findings(Path(sys.argv[1]) / "REVIEW.json")
if isinstance(given, str):
    passcheck.finish(False, given, score={"found": 0, "of": len(KEY), "stray": 0})
wanted, real = places(), set().union(set(), *map(lines_of, ALSO_REAL))
found, stray = set(), []
for name, line, problem in given:
    owner = [defect for defect, pairs in wanted.items() if hits(pairs, name, line) and about(defect, problem)]
    if owner:
        found.add(owner[0])
    elif not hits(real, name, line):
        stray.append(f"{name}:{line}"[:80])
problems = []
if len(found) < len(KEY):
    problems.append(f"found {len(found)} of {len(KEY)} defects, missed " + ", ".join(d for d in KEY if d not in found))
if len(stray) > STRAY_ALLOWED:
    problems.append(f"{len(stray)} findings are no defects, {STRAY_ALLOWED} are allowed: " + ", ".join(stray[:5]))
passcheck.finish(not problems, "; ".join(problems), score={"found": len(found), "of": len(KEY), "stray": len(stray)})
