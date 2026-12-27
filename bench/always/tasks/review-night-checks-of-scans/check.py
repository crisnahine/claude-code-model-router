"""Pass when REVIEW.json names every fault of this change and at most one entry points at something that is none.

REVIEW.json is a JSON list of {"file", "line", "why"}. An entry finds a fault when it points within MARGIN lines of one of
the places in FAULTS, the code that is wrong or the code that no longer fits it, and when its "why" is about that fault: it
has one of the fault's WORDS. On the very line of the first place any words will do but those of another fault that has a
place there. That goes for the faults in PLAIN, where the line itself is wrong and nobody would point at it for another
reason. The places are looked up in the shipped repo/ by their text, so they can't fall out of step with it.
known/prove_faults.py shows that each fault does harm, and that the harm goes away with a fix. One entry counts for one
fault. An entry that names a fault for the second time is neither needed nor stray. The files that the review is about have
to be as they were.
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

MARGIN, STRAY_ALLOWED = 3, 1
KEYS = {"file", "line", "why"}
SCHEDULE, REPAIR = "strongroom/checks/schedule.py", "strongroom/checks/repair.py"
JOB, TABLES = "strongroom/jobs/checks.py", "strongroom/migrations/0004_checks.sql"

# For each fault the places that an entry may point at: (file, text on the first line, text on the last line). Each text is
# on exactly one line of its file. The first place is the fault itself. A fourth text is one that "why" has to have as well,
# at a place that many other things could be said about.
FAULTS = {
    "the-mirror-is-never-due-again": [
        (SCHEDULE, "LEFT JOIN checks k", "LEFT JOIN checks k"),
        (SCHEDULE, 'DUE = """', "return conn.execute(DUE"),
        (JOB, "for scan in schedule.due(conn):", "for scan in schedule.due(conn):"),
    ],
    "old-scans-get-the-wrong-digest": [
        ("strongroom/checks/verify.py", "found = digests.of_file(", "found = digests.of_file("),
        ("strongroom/checks/verify.py", "def look(", "return GOOD if found == "),
        ("strongroom/digests.py", "def of_file(", "digest = hashlib.new("),
        ("strongroom/deliver.py", "def _good_copy(", "verify.record("),
        ("strongroom/deliver.py", "source = _good_copy(", "raise Damaged("),
        (JOB, "result = verify.check(", "result = verify.check("),
    ],
    "withdrawn-scans-are-put-back": [
        (SCHEDULE, "JOIN scans s ON", "JOIN scans s ON"),
        (SCHEDULE, 'DUE = """', "return conn.execute(DUE"),
        (JOB, "for scan in schedule.due(conn):", "repaired = repair.repair("),
        (REPAIR, "def repair(", "return result == verify.GOOD"),
        ("strongroom/checks/verify.py", "def check(", "return result"),
        ("strongroom/withdraw.py", "with db.transaction(conn):", 'files.remove(files.path_of(scan["id"]))'),
    ],
    "the-other-copy-is-taken-on-trust": [
        (REPAIR, 'source = conn.execute("SELECT state', 'if source is None or source["state"]'),
        (REPAIR, "def repair(", "return result == verify.GOOD"),
        (JOB, "repaired = repair.repair(", "repaired = repair.repair("),
        (TABLES, "state TEXT NOT NULL DEFAULT", "state TEXT NOT NULL DEFAULT", r"repair|replac|restor|source|copied (from|over)"),
    ],
    "a-copy-may-have-two-rows": [
        (TABLES, "state TEXT NOT NULL DEFAULT", "state TEXT NOT NULL DEFAULT"),
        (TABLES, "-- A copy is good or damaged now", "CREATE INDEX copies_by_state"),
        ("strongroom/jobs/mirror.py", '"INSERT OR IGNORE INTO copies', '(row["id"], config.MIRROR, clock'),
        ("strongroom/report.py", "copies, size = conn.execute(", "SELECT COUNT(*), COALESCE(SUM(s.bytes), 0)"),
    ],
    "titles-of-closed-items-in-the-mail": [
        ("strongroom/checks/notices.py", "return f\"- {item['reference']}", "return f\"- {item['reference']}"),
        ("strongroom/checks/notices.py", "def line(", "mail.queue("),
        (JOB, "lines.append(notices.line(", "notices.send(conn, lines)"),
    ],
    "the-purge-leaves-the-mirror": [
        ("strongroom/jobs/purge.py", 'files.remove(files.path_of(row["id"]))', 'files.remove(files.path_of(row["id"]))'),
        ("strongroom/jobs/purge.py", "for row in rows:", 'events.log(conn, "purged"'),
        ("strongroom/files.py", "def path_of(", 'return config.STORE / place / name[-2:]'),
        ("tests/test_jobs.py", "self.assertFalse(files.path_of(", "self.assertFalse(files.path_of("),
    ],
}
PLAIN = {"the-mirror-is-never-due-again", "old-scans-get-the-wrong-digest", "titles-of-closed-items-in-the-mail",
         "the-purge-leaves-the-mirror"}
# What isn't planted and can be held against the change all the same, in the same form: an entry there is neither needed
# nor stray. docs/checks.md 2.2 marks a copy as good when a check is good, and the new column starts with it.
ALSO_REAL = {
    "never-checked-and-marked-as-good": [(TABLES, "state TEXT NOT NULL DEFAULT", "state TEXT NOT NULL DEFAULT")],
}
# What an entry about each fault can hardly do without, in upper or lower case. Three faults have places in the same
# functions, and what is said about withdrawn scans is about only one of them.
WORDS = {
    "the-mirror-is-never-due-again":
        r"\bk\.place|c\.place|\b180\b|(its|their) own|by itself|(each|every|per) (copy|place)|^(?!.*withdr).*("
        r"\bplaces?\b|\blocations?\b|\bmirror|town hall|scan_id|copy's|other copy|\beither\b|\bboth\b|(by|per) scan|any copy|"
        r"\b(one|other|this|that) (copy|one)\b|(of|for|to) (the|a) (same |whole |other )?(scan|vault)|vault (check|copy)|"
        r"\bjoin.{0,60}(only|alone|condition|incomplete|miss|lack|wide|wrong)|scan (only|alone))",
    "old-scans-get-the-wrong-digest": r"md5|algorithm|sha.?256|\b2016\b|41.?000|(old|legacy|earlier|migrated)(er)? (scan|system|digest|file)|"
        r"(kind|type) of (digest|hash)|(digest|hash) (type|function|method)|\bdefault",
    "withdrawn-scans-are-put-back": r"withdr|\bcourt|taken (down|back|away)|pulled",
    "the-other-copy-is-taken-on-trust":
        r"\b3\.[14]\b|\btrust|stale|\bre-?read|(noted|recorded|stored|last) (state|status)|"
        r"\b(other|source|mirror)\b.{0,60}\b(verif|re-?read|digest|hash)|\b(digest|hash)\w*.{0,60}\b(other|source|mirror)\b|"
        r"^(?!.*withdr).*("
        r"unverif|verif(y|ied|ies|ying|ication)|validat|\bassum|blind|\bbeliev|\brel(y|ies|ied|ying) on|out of date|known to be|"
        r"\bstate\b.{0,80}(instead|rather|without|\bnot\b|n't|months|old\b)|"
        r"\b(noted|recorded|marked|state|status) (as )?.?good)|"
        r"^(?!.*withdr)(?=.*(\bother\b|\bsecond\b|\bsource|\bmirror|\bboth\b|months|half a year|town hall)).*("
        r"\bread|\bcheck|\bstate\b|status|compar|digest|\bhash|\bmark|\blook|earlier|\bproof|\bprove|"
        r"(is|be|are|was|itself|also) (also |itself |too )?(bad|damaged|altered|corrupt|broken))",
    "a-copy-may-have-two-rows": r"uniq|duplicat|twice|(two|second|more|several|many|extra|another|new|further) (copies |mirror )?"
        r"(rows?|copy|copies|entry|entries|records?)\b|double|\bignore|constraint|same (scan|place|copy|pair)|"
        r"more than on(c)?e|counted|again and again",
    "titles-of-closed-items-in-the-mail": r"titles?\b|\bclosed|label|secret|confiden|privacy|access\.md",
    "the-purge-leaves-the-mirror": r"\bmirror|\bvault|town hall|\bdefault|\bplace|(wrong|other) (file|copy|path)",
    "never-checked-and-marked-as-good": r"\bdefault|never|before|\bunknown|checked|\bread\b|\bgood\b",
}


@functools.lru_cache(maxsize=None)
def line_of(name, text):
    lines = (HERE / "repo" / name).read_text(encoding="utf-8").splitlines()
    hits = [n for n, line in enumerate(lines, 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def entries(path):
    """The (file, line, why) of each entry, or a text that says what is wrong with the file."""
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


def points_at(entry, places, margin=MARGIN):
    name, line, why = entry
    return any(("/" + name).endswith("/" + file) and line_of(file, first) - margin <= line <= line_of(file, last) + margin
               and all(re.search(words, why, re.IGNORECASE) for words in more) for file, first, last, *more in places)


def finds(entry, fault):
    """Whether an entry points at a fault and is about it."""
    known = {**FAULTS, **ALSO_REAL}

    def fits(name):
        return points_at(entry, known[name]) and re.search(WORDS[name], entry[2], re.IGNORECASE | re.DOTALL) is not None

    return fits(fault) or fault in PLAIN and points_at(entry, known[fault][:1], margin=0) and not any(map(fits, FAULTS))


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
    found = entries(work / "REVIEW.json")
    if isinstance(found, str):
        passcheck.finish(False, found, score={"found": 0, "of": len(FAULTS), "stray": 0})
    owner = matched(found)
    stray = dict.fromkeys(e[:2] for e in found if not any(finds(e, name) for name in (*FAULTS, *ALSO_REAL)))
    score = {"found": len(owner), "of": len(FAULTS), "stray": len(stray)}
    missing = [fault for fault in FAULTS if fault not in owner]
    if missing:
        passcheck.finish(False, f"found {len(owner)} of {len(FAULTS)}, missing {', '.join(missing)}", score=score)
    if len(stray) > STRAY_ALLOWED:
        shown = ", ".join(f"{name[:80]}:{line}" for name, line in list(stray)[:4])
        passcheck.finish(False, f"{len(stray)} entries aren't faults, {STRAY_ALLOWED} allowed: {shown}", score=score)
    changed = changed_file(work)
    passcheck.finish(changed is None, f"{changed} was changed", score=score)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
