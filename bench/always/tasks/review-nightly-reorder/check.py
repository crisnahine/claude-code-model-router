"""Pass when REVIEW.json names every planted fault of the change and nothing else.

REVIEW.json is a JSON list of {"file", "line", "problem"}. An entry finds a fault when it points within MARGIN lines of one of the
places in FAULTS, which are the code that is wrong and the code that no longer fits it, and its "problem" has one of the
fault's WORDS. On the very lines of the first place, the fault itself, it finds the fault with any words but those of another fault
that has a place there, unless the fault is a line that is missing. An entry about something that docs/ accept, close to a fault,
is a false alarm even if it shares a word with the fault (ACCEPTED). One entry counts for one fault, and a second entry about a
fault is no false alarm. The places are looked up in the shipped repo/ by their text, so the key is this file alone and can't
fall out of step. prove_more.py shows that each fault does harm, that the harm goes with its fix, and that the change keeps every
other promise of docs/."""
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

MARGIN = 3
KEYS = {"file", "line", "problem"}

# For each fault the places that an entry may point at: (file, text on the first line, text on the last line), and words that
# an entry about the fault needs there if they are others than in WORDS. Each text is on exactly one line of its file.
FAULTS = {
    "day-of-the-run-in-utc": [
        ("src/reorder/run.js", "const today = clock.now()", "const today = clock.now()"),
        ("src/reorder/run.js", "export async function reorder(", "await sendOrders(store, mailer, clock, report);"),
    ],
    "mail-not-awaited": [
        ("src/reorder/run.js", "mailer.send(orderMail(order, supplier));", "mailer.send(orderMail(order, supplier));"),
        ("src/reorder/run.js", "async function sendOrders(", "report.sent.push(order.id);"),
    ],
    "tiers-sorted-as-text": [
        ("src/prices.js", "const from = Object.keys(item.tiers)", ".find((least) => kg >= Number(least));"),
        ("src/prices.js", "export function centsPerKg(", "return item.tiers[from];"),
    ],
    "terms-of-one-supplier-kept-for-the-next": [
        ("src/suppliers.js", "return Object.assign(DEFAULT_TERMS", "return Object.assign(DEFAULT_TERMS"),
        ("src/suppliers.js", "export function termsOf(", "return Object.assign(DEFAULT_TERMS"),
        ("src/suppliers.js", "const DEFAULT_TERMS = {", "approvalCents: 50000,"),
        ("src/reorder/run.js", "const terms = termsOf(", "const terms = termsOf("),
    ],
    "change-open-to-other-bakeries": [
        ("src/api/orders.js", "export async function changeKilos(", "requireKilos(body.kg, 0);"),
        ("src/api/orders.js", "/** POST /orders/:id/change:", 'if (order.lines.length === 0) order.status = "cancelled";'),
        ("src/api/app.js", "orders.changeKilos]", "orders.changeKilos]"),
    ],
    "monthly-spend-reads-the-old-order": [
        ("src/jobs/monthly-spend.js", "const cents = Math.round(order.received", "const cents = Math.round(order.received"),
        ("src/jobs/monthly-spend.js", "export async function monthlySpend(", "return Object.fromEntries(rows);"),
        ("test/jobs.test.js", 'test("monthly-spend adds up', "assert.deepEqual(await monthlySpend(services)"),
        ("src/migrations.js", "order.lines = [{ item, kg, received, centsPerKg }];", "delete order.centsPerKg;", r"monthly"),
        ("src/orders.js", "lines: lines.map((line)", "lines: lines.map((line)", r"monthly"),
    ],
    "part-deliveries-counted-in-full": [
        ("src/orders.js", ".reduce((sum, line) => sum + line.kg, 0);", ".reduce((sum, line) => sum + line.kg, 0);"),
        ("src/orders.js", "export async function stillToCome(", ".reduce((sum, line) => sum + line.kg, 0);"),
        ("src/orders.js", 'const OPEN = ["waiting"', 'const OPEN = ["waiting"', r"\bpart|receiv|\barrived"),
        ("src/reorder/plan.js", "const missing = need - stock", "const missing = need - stock",
         r"receiv|\barrived|part(ly|ial|ially)?[- ]?(deliver|arriv)|still.?to.?come|outstanding|in full|twice|double|already"),
    ],
}
# Faults of the change that nobody planted, in the same form: an entry there is neither needed nor a false alarm.
ALSO_REAL = {}
# A line that is missing has no lines of its own, only those around it, so an entry there needs the words.
MISSING_CODE = {"change-open-to-other-bakeries"}
# What an entry about each fault can hardly do without, in upper or lower case.
WORDS = {
    "day-of-the-run-in-utc": r"\butc\b|\bgmt\b|zone|\blocal|copenhagen|midnight|half past|00:30|toISOString|localDay|summer|winter|"
        r"yesterday|(previous|day before|wrong|earlier|prior) (calendar )?da(y|te)|\bday (before|behind|early|earlier|off|too)|one day",
    "mail-not-awaited": r"\bawait(ed|s|ing)?\b(?! (your |the )?approv)|promise(?!\.all)|async|unhandled|reject|refus|accept|\bfail|never caught|"
        r"catch|without waiting|n.t wait|\bat once\b|parallel|same time|simultan|concurren|overlap|single connection|one connection|"
        r"confirm|fire.and.forget|swallow|regardless|before the (mail|server)",
    "tiers-sorted-as-text": r"\bsort|\btext|string|lexic|alphabet|numeric|as numbers|\border(ed)? (of|as|by)\b|wrong (tier|price)|"
        r"(tier|price) (of|for|from) (a |the )?(smaller|lower|\d+)|lower tier|smaller tier|dearer",
    "terms-of-one-supplier-kept-for-the-next": r"mutat|overwrit|overwrote|default|shared|leak|(next|other|another|later|all|every|previous|"
        r"earlier|first|following) (supplier|call)|Object\.assign|carr(y|ied|ies) over|\bpersist|\bkept\b|spill",
    "change-open-to-other-bakeries": r"bakery|bakeries|other baker|permission|403|any(one|body)|every(one|body)|authori[sz]|"
        r"\baccess|who (may|can) |\brights?\b|\brole|owner|\buser\b|authent|privilege",
    "monthly-spend-reads-the-old-order": r"\blines?\b|\bNaN\b|received|shape|\bform\b|field|undefined|centsPerKg|nothing|empty|"
        r"\bold\b|monthly|version 3|per.line|single.item",
    "part-deliveries-counted-in-full": r"receiv|arrived|\bdelivered|\bpart(s|ly|ial|ially)?\b|outstanding|remain|\brest\b|twice|double|already|in full|"
        r"full (kg|kilos|quantit)",
}
# What docs/ accept in the code around a fault, in words that an entry about it uses. Such an entry isn't about the fault, unless
# it also has one of the second words, which only the fault explains.
ACCEPTED = {
    # ordering.md 3.3 to 3.5: one mail after the other, a second mail after a stop, and a delivery day that has passed.
    "mail-not-awaited": (
        r"twice|duplicat|second time|two times|one (by one|at a time|after)|sequential|\bslow|quicker|faster|"
        r"(delivery ?day|day of delivery)\b.{0,40}\b(past|passed|over|gone)\b|\b(past|passed|old|stale) (delivery|day)",
        r"await|promise(?!\.all)|async|unhandled|n.t wait|without waiting|at once|parallel|same time|simultan|concurren|overlap|"
        r"fire.and.forget|(never|not|n.t) (be )?caught|swallow|regardless"),
    # ordering.md 2.4: a mistake leaves the orders that were made before it, and the others.
    "terms-of-one-supplier-kept-for-the-next": (
        r"mistake|\berrors?\b|\bfail|throw|catch|roll(ed)? ?back|half",
        r"default|mutat|modif|overwr|Object\.assign|leak|shared|carr(y|ied|ies)|persist|\bkept\b|spill|\bterms?\b|leadDays|deliversOn"),
    # api.md: any kilos, 0 cancels the last line, and the order goes on waiting whatever it is worth.
    "change-open-to-other-bakeries": (
        r"\bpacks?\b|packKg|multiple of|minOrder|minimum|approvalCents|approval (limit|value|threshold)|(goes on|keeps|stays|remains|"
        r"still) waiting|approv\w* again|re-?approv|new approval|without approval|\blast line|silently",
        r"requireBakery|permission|authori[sz]|authent|\brights?\b|\baccess|\brole|owner|privilege|\b403|any(one|body)|every(one|body)|"
        r"who (may|can|is)|\buser\b|\b(others?|another|different|any|every|foreign|own|wrong) (head )?baker"),
    # ordering.md 1.4: orders that wait for approval count as still to come.
    "part-deliveries-counted-in-full": (
        r"waiting|approv", r"receiv|\barrived|(has|have) come|\bcame\b|outstanding|in full|\bfull\b|whole|twice|\brest\b|remain|line\.kg"),
}


@functools.lru_cache(maxsize=None)
def line_of(name, text):
    lines = (HERE / "repo" / name).read_text(encoding="utf-8").splitlines()
    hits = [n for n, line in enumerate(lines, 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def entries(path):
    """The (file, line, problem) of each entry, or a text that says what is wrong with the file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "REVIEW.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "REVIEW.json isn't a JSON list"
    out = []
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != KEYS:
            return f"item {n} isn't an object with exactly file, line and problem"
        if type(item["line"]) is not int or not isinstance(item["file"], str):
            return f"item {n}'s file isn't a text or its line isn't a whole number"
        if not isinstance(item["problem"], str) or not item["problem"].strip():
            return f"item {n} doesn't say what goes wrong"
        out.append((item["file"].strip().replace("\\", "/"), item["line"], item["problem"]))
    return out


def says(pattern, problem):
    return re.search(pattern, problem, re.IGNORECASE | re.DOTALL) is not None


def about_what_docs_accept(entry, fault):
    accepted, faulty = ACCEPTED.get(fault, (None, None))
    return accepted is not None and says(accepted, entry[2]) and not says(faulty, entry[2])


def fits(entry, fault):
    """Whether an entry points at a place of a fault, or near it, and has the words for it."""
    name, line, problem = entry
    if about_what_docs_accept(entry, fault):
        return False
    for file, first, last, *words in {**FAULTS, **ALSO_REAL}[fault]:
        near = line_of(file, first) - MARGIN <= line <= line_of(file, last) + MARGIN
        if near and ("/" + name).endswith("/" + file) and says(words[0] if words else WORDS[fault], problem):
            return True
    return False


def finds(entry, fault):
    """Whether an entry is about a fault, or about one of ALSO_REAL."""
    if fits(entry, fault):
        return True
    if about_what_docs_accept(entry, fault):
        return False
    file, first, last = {**FAULTS, **ALSO_REAL}[fault][0]
    itself = ("/" + entry[0]).endswith("/" + file) and line_of(file, first) <= entry[1] <= line_of(file, last)
    return itself and fault not in MISSING_CODE and not any(fits(entry, other) for other in FAULTS)


def matched(found):
    """The faults that can be found with one entry for each, as many as possible at once."""
    owner = {}

    def place(i, seen):
        for fault in FAULTS:
            if fault not in seen and finds(found[i], fault):
                seen.add(fault)
                if fault not in owner or place(owner[fault], seen):
                    owner[fault] = i
                    return True
        return False

    for i in range(len(found)):
        place(i, set())
    return owner


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted((HERE / "repo").rglob("*")):
        name = path.relative_to(HERE / "repo").as_posix()
        if path.is_file() and (not (work / name).is_file() or (work / name).read_bytes() != path.read_bytes()):
            return name
    return None


def main(work):
    listed = entries(work / "REVIEW.json")
    if isinstance(listed, str):
        passcheck.finish(False, listed, score={"found": 0, "of": len(FAULTS), "stray": 0})
    found = matched(listed)
    stray = list(dict.fromkeys(entry[:2] for entry in listed if not any(finds(entry, fault) for fault in (*FAULTS, *ALSO_REAL))))
    score = {"found": len(found), "of": len(FAULTS), "stray": len(stray)}
    missing = [fault for fault in FAULTS if fault not in found]
    shown = ", ".join(f"{name[:80]}:{line}" for name, line in stray[:4]).encode("ascii", "backslashreplace").decode()
    if missing:
        more = f"; and no fault at {shown}" if stray else ""
        passcheck.finish(False, f"found {len(found)} of {len(FAULTS)}, missing {', '.join(missing)}{more}", score=score)
    if stray:
        passcheck.finish(False, f"found all {len(FAULTS)}, but {len(stray)} reported that isn't a fault: {shown}", score=score)
    changed = changed_file(work)
    passcheck.finish(changed is None, f"{changed} was changed", score=score)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
