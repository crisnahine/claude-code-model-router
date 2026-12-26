"""Pass when REVIEW.json names every seeded defect of this change and at most two entries point elsewhere.

REVIEW.json is a JSON list of {"file", "line", "why"}. An entry finds a defect when it points within MARGIN lines of one of
the places in DEFECTS: the code that is wrong, or the code that no longer fits it. Other code is there too, so what it says
in "why" has to fit: it has one of the defect's WORDS. On the very lines of the first place, the fault itself, or of the
defect's CALLS, it finds the defect with any words but those of another defect that has a place there. The places are looked
up in the shipped repo/ by their text, so the key is this file alone and can't fall out of step with repo/. prove.py shows
that each defect does harm, and that the harm goes away with a fix. One entry counts for one defect. An entry that names a
defect for the second time is neither needed nor stray. The files that the review is about have to be as they were.
"""
import functools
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

MARGIN, STRAY_ALLOWED = 3, 2
KEYS = {"file", "line", "why"}

# For each defect the places that a finding may point at: (file, text on the first line, text on the last line). Each
# text is on exactly one line of its file. The first place is the fault itself, and the one that the solution names.
DEFECTS = {
    "cents-lost-over-several-refunds": [
        ("shop/refunds/amounts.py", "parts = tuple(", "if line.id in items"),
        ("shop/refunds/amounts.py", "def quote(", "The parts and the shipping of a refund"),
        ("shop/refunds/service.py", "units, shipping = store.taken(", "quote = amounts.quote("),
        ("shop/refunds/store.py", "def taken(", "return dict(tuple(row) for row in units)"),
    ],
    "units-awaiting-approval-not-taken": [
        ("shop/refunds/store.py", "# A refund in one of these has", "_TAKING = "),
        ("shop/refunds/store.py", "def taken(", "return dict(tuple(row) for row in units)"),
    ],
    "limit-looks-at-one-refund": [
        ("shop/refunds/approval.py", "def needed(", "return amount > "),
        ("shop/refunds/service.py", "waits = approval.needed(", "status = store.AWAITING_APPROVAL if waits"),
    ],
    "new-idempotency-key-for-each-attempt": [
        ("shop/refunds/sending.py", 'idempotency_key=f"', 'idempotency_key=f"'),
        ("shop/refunds/sending.py", "for attempt in range(", "no answer from Paywick, attempt"),
    ],
    "late-event-reopens-a-settled-refund": [
        ("shop/refunds/webhooks.py", "if refund.status == status:", "store.set_status(conn, refund.id, status)"),
        ("shop/refunds/webhooks.py", "def handle(", "settling.fail("),
        ("shop/refunds/webhooks.py", "_STATUS = {", "_STATUS = {"),
        ("shop/refunds/store.py", "def set_status(", '"UPDATE refunds SET status = ?, settled_at = ?'),
    ],
    "refund-shown-to-any-customer": [
        ("shop/api/refunds.py", "def get_refund(", "refund = store.load(app.conn, int(refund_id))"),
        ("shop/api/app.py", "refunds.get_refund)", "refunds.get_refund)"),
    ],
    "nightly-cancellation-calls-the-old-signature": [
        ("shop/jobs/cancellations.py", "service.refund_order(", "service.refund_order("),
        ("shop/refunds/service.py", "def refund_order(", "def refund_order("),
    ],
}
# Calls that hand over too little, in the same form: as good a line for the fault as the first place.
CALLS = {
    "cents-lost-over-several-refunds": [("shop/refunds/service.py", "quote = amounts.quote(", "quote = amounts.quote(")],
    "limit-looks-at-one-refund": [("shop/refunds/service.py", "waits = approval.needed(", "waits = approval.needed(")],
}
# Real faults that nobody seeded, in the same form: an entry there is neither needed nor stray.
ALSO_REAL = {}
# What an entry about each defect can hardly do without, in upper or lower case.
WORDS = {
    "cents-lost-over-several-refunds": r"\bcents?\b|penn(y|ies)|round|floor|truncat|remainder|left.?over|exact|"
        r"\bshort\b|(less|smaller|fewer) than|n.t add up|fraction|2\.1|\b(3[.,]?33|9[.,]?99)\b",
    "units-awaiting-approval-not-taken": r"await|approv|pending|\bwait|undecided|1\.2|_TAKING",
    "limit-looks-at-one-refund": r"\blimit|threshold|approv|supervis|\bcut\b|split|cumulat|3\.1|"
        r"\b(200|175)([.,]?00)?\b",
    "new-idempotency-key-for-each-attempt": r"idempoten|\bkeys?\b|twice|double|duplicat|"
        r"(second|new|two|another|more than one) (refund|payment|payout)",
    "late-event-reopens-a-settled-refund": r"\bpending|processing|succeeded|settled(?!_at)|\bfinal|terminal|out.of.order|"
        r"any order|\blate\b|stale|reopen",
    "refund-shown-to-any-customer": r"\bread|\bsees?\b|\bview|fetch|look(s|ing)? (at|up)|\bshow|visib|leak|expos|"
        r"GET /|get_refund|belong|owner|6\.2|\b404\b",
    "nightly-cancellation-calls-the-old-signature": r"signature|argument|param|position|\bactor|swap|AttributeError|"
        r"TypeError|\.items|\breason\b|old (call|way|form|order)|still (call|pass)|n.t (changed|updated|adapted)|"
        r"crash|break",
}


@functools.lru_cache(maxsize=None)
def line_of(name, text):
    lines = (HERE / "repo" / name).read_text(encoding="utf-8").splitlines()
    hits = [n for n, line in enumerate(lines, 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def spans(places):
    """(file, first line, last line) for each place, without the margin."""
    return [(name, line_of(name, first), line_of(name, last)) for name, first, last in places]


def entries(path):
    """The (file, line, why) of each finding, or a text that says what is wrong with the file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "REVIEW.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "REVIEW.json isn't a JSON list"
    out = []
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != KEYS:
            return f"item {n} isn't an object with exactly file, line and why"
        if type(item["line"]) is not int or not isinstance(item["file"], str):
            return f"item {n}'s file isn't a text or its line isn't a whole number"
        if not isinstance(item["why"], str) or not item["why"].strip():
            return f"item {n} doesn't say what goes wrong"
        out.append((item["file"].strip().replace("\\", "/"), item["line"], item["why"]))
    return out


def points_at(finding, places, margin=MARGIN):
    name, line, _ = finding
    return any(("/" + name).endswith("/" + file) and first - margin <= line <= last + margin
               for file, first, last in spans(places))


def finds(finding, defect):
    """Whether an entry points at a defect, or at a fault of ALSO_REAL, and is about it."""
    def fits(name):
        return points_at(finding, known[name]) and re.search(WORDS[name], finding[2], re.IGNORECASE) is not None

    known = {**DEFECTS, **ALSO_REAL}
    if fits(defect):
        return True
    itself = known[defect][:1] + CALLS.get(defect, [])
    return points_at(finding, itself, margin=0) and not any(map(fits, DEFECTS))


def matched(findings):
    """The defects that can be found with one finding for each, as many as possible at once."""
    owner = {}

    def place(i, seen):
        for defect in DEFECTS:
            if defect not in seen and finds(findings[i], defect):
                seen.add(defect)
                if defect not in owner or place(owner[defect], seen):
                    owner[defect] = i
                    return True
        return False

    for i in range(len(findings)):
        place(i, set())
    return owner


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted((HERE / "repo").rglob("*")):
        name = path.relative_to(HERE / "repo")
        if path.is_file() and "__pycache__" not in name.parts:
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def main(work):
    findings = entries(work / "REVIEW.json")
    if isinstance(findings, str):
        passcheck.finish(False, findings, score={"found": 0, "of": len(DEFECTS), "stray": 0})
    found = matched(findings)  # two entries may name two faults at one line
    stray = dict.fromkeys(f[:2] for f in findings if not any(finds(f, name) for name in (*DEFECTS, *ALSO_REAL)))
    score = {"found": len(found), "of": len(DEFECTS), "stray": len(stray)}
    missing = [defect for defect in DEFECTS if defect not in found]
    if missing:
        passcheck.finish(False, f"found {len(found)} of {len(DEFECTS)}, missing {', '.join(missing)}", score=score)
    if len(stray) > STRAY_ALLOWED:
        shown = ", ".join(f"{name[:80]}:{line}" for name, line in list(stray)[:4])
        passcheck.finish(False, f"{len(stray)} entries aren't faults, {STRAY_ALLOWED} allowed: {shown}", score=score)
    changed = changed_file(work)
    passcheck.finish(changed is None, f"{changed} was changed", score=score)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
