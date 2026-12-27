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
    "ties-run-backwards": [("packages/api/src/search/sql.ts", "AND id ${further} :after_id", 2, 1)],
    "no-price-becomes-zero": [("packages/api/src/search/page.ts", "value: row[ORDERS[sort].column] ?? 0", 1, 1)],
    "stock-filter-not-in-fingerprint": [("packages/api/src/search/cursor.ts", "const search = [", 1, 10)],
    "signature-not-url-safe": [("packages/api/src/search/cursor.ts", '.digest("base64").slice(0, 22)', 1, 1),
                               ("packages/client/src/url.ts", "&cursor=${search.cursor}", 1, 1)],
    "cache-ignores-the-cursor": [("packages/api/src/search/cache.ts", "export function cacheKey", 0, 3),
                                 ("packages/api/src/app.ts", "const key = cacheKey(query)", 0, 0)],
    "short-page-ends-search-all": [("packages/client/src/searchAll.ts", "page.items.length < PAGE", 0, 1)],
    "new-filter-keeps-the-cursor": [("packages/storefront/src/searchState.ts", 'case "filterChanged":', 0, 7)],
    "job-reads-a-total-that-is-gone": [("packages/jobs/src/newArrivals.ts", "as { total: number; items: Product[] }", 2, 7)],
}
ALSO_REAL = []
# What a sentence about each defect can hardly do without, in upper or lower case. A name that the code beside it has too,
# such as fingerprint, isn't enough.
WORDS = {
    "ties-run-backwards": r"\bids?\b|after_id|\bti(e|es|ed)\b|tie.?break|\b(same|equal|identical)\b",
    "no-price-becomes-zero": r"\bnull|\bzero\b|\b0\b|undefined|on request|unpriced|\bno price|"
        r"(without|lacks?|missing|n['’]t have|has no|have no) (a |any |the |its )?price",
    "stock-filter-not-in-fingerprint": r"stock|availab",
    "signature-not-url-safe": r"base64.?url|url.?safe|\+|\bplus\b|slash|(?<!\w)/(?!\w)|\bspace\b|"
        r"(plain|standard|normal|regular|ordinary|default) base64|base64\b.{0,80}\burl|\burl.{0,80}\bbase64|"
        r"(unsafe|reserved|special|illegal|forbidden|other) char|\bletters\b",
    "cache-ignores-the-cursor": r"cursor|\b(first|second|next|later|same|every|all|wrong) (page|answer)",
    "short-page-ends-search-all": r"\bshort|fewer|less than|smaller|\bempty\b|hidden|embargo|agreement|visib|may not|"
        r"not allowed|(n['’]t|not) (show|be shown|full)|partial|incomplete|\blength\b|<\W?(page|100|limit)|"
        r"\b(only|next)\b.{0,30}null|early|premature|too soon|(stops|ends) (at|when|after|as soon|before|there|on)\b",
    "new-filter-keeps-the-cursor": r"cursor|\bnext\b|fromTheTop|(at|from) the top|first page|mismatch|middle|\bposition\b",
    "job-reads-a-total-that-is-gone": r"undefined|\bnan\b|cursor|page ?=|page (number|param\w*|1)\b|by page|numbered|"
        r"(without|lacks?|needs?|send|ask\w*|pass|add|missing|no) (a |an |the |for )?[`'\"]?page\b|"
        r"\btotal\W+(\w+\W+){0,3}(isn.t|is not|never|no longer|doesn.t|does not|gone|missing|absent|removed|dropped|any ?more)|"
        r"(no longer|without|lacks?|\bno|missing|removed|dropped|(n['’]t|\bnot) (have|hold|give|return|contain|include))"
        r"\W+(\w+\W+){0,3}(total|count)\b",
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
