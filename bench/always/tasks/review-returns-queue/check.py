"""Pass when REVIEW.json names all six planted faults of this change and nothing that isn't a fault.

REVIEW.json is a JSON list of {"file", "line", "why"}. An entry finds a fault when it points within a few lines of one of the places in
FAULTS: the code that is wrong, or other code that doesn't fit it. Much code is near those, so what the entry says in "why" has to
have one of the fault's WORDS. On the very lines of the first place, the fault itself, any words will do but those of another fault
that has a place there. The places are looked up in repo/ by their text. One entry counts for one fault. An entry that names a fault for
the second time is no false alarm, and neither is one about ALSO_FAIR. prove_faults.py shows that each fault does harm and that the
harm goes away with it. The files that the review is about have to be as they were."""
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
MARGIN_OF = {"boxoffice/migrations/0002_returns_queue.sql": 1}  # the old table is dropped two lines further down, which is right
KEYS = {"file", "line", "why"}
OFFERS, WAITING, SALES, WEB = "boxoffice/offers.py", "boxoffice/waiting.py", "boxoffice/sales.py", "boxoffice/web.py"
MIGRATION = "boxoffice/migrations/0002_returns_queue.sql"

# For each fault the places that an entry may point at: (file, text on the first line, text on the last line). Each text is on exactly
# one line of its file. A number says how many lines after the last one belong to the place. The first place is the fault itself.
FAULTS = {
    "late-offers-can-be-taken": [
        (OFFERS, "def _open_offer(", "return offer, entry"),
        (OFFERS, "def take(", "return order"),
        (OFFERS, "def decline(", "_decline(conn, *_open_offer("),
        (WEB, "def take_offer(", 'return 201, {"order": order.id}'),
        (WEB, "def decline_offer(", "offers.decline("),
    ],
    "queue-goes-by-id": [
        (WAITING, "def in_order(", "return [Entry(*row) for row in rows.fetchall()]"),
        (WAITING, "def position(", "return ahead + 1"),
        (WAITING, "def to_the_back(", "(WAITING, clock.now(), entry.id),"),
        (OFFERS, "for entry in waiting.in_order(", "block = side_by_side(left"),
        (OFFERS, "waiting.to_the_back(", "waiting.to_the_back("),
    ],
    "offered-seats-go-into-any-basket": [
        (SALES, "def _can_be_held(", "return seat.status != seats.HELD or"),
        (SALES, "def hold(", "return until"),
        ("boxoffice/seats.py", 'FREE, HELD, OFFERED, SOLD = "free"', 'FREE, HELD, OFFERED, SOLD = "free"'),
        (OFFERS, "seats.set_status(conn, block, seats.OFFERED)", "seats.set_status(conn, block, seats.OFFERED)"),
        (OFFERS, "def take(", "return order"),
        (SALES, "offers.hand_out(", "offers.hand_out("),
        (WEB, "def hold(", 'return 200, {"held_until"'),
    ],
    "total-from-one-price": [
        (OFFERS, "total = ", "total = "),
        (OFFERS, "def _offer(", 'f"We have {names} for you'),
        (WEB, '"total": offer.total,', '"total": offer.total,'),
    ],
    "served-people-move-too": [
        (MIGRATION, "-- The phone list moves into the queue.", "ORDER BY noted_at, id;"),
    ],
    "leaving-keeps-the-offer-open": [
        (OFFERS, "def leave(", "this customer isn't in the queue", 1),
        (OFFERS, "def _run_out(", "Our offer has run out.", 2),
        (WAITING, "def to_the_back(", "(WAITING, clock.now(), entry.id),"),
        (WEB, "def leave_queue(", "offers.leave("),
    ],
}
# What nobody planted and a careful reader may still report, in the same form. An entry about it is neither needed nor a false alarm.
ALSO_FAIR = {
    # Until the job has come by, a place in the queue shows an offer that has run out, with its time.
    "a-run-out-offer-is-shown": [
        (OFFERS, "def open_of(", 'return load(conn, row["id"]) if row else None'),
        (WEB, "def _place(", '"expires_at": offer.expires_at,'),
        (WEB, "def see_place(", "waiting.of_customer("),
    ],
    # That can happen, but only because nobody looks at expires_at: an offer ends an hour before the start at the latest.
    "taken-after-the-start": [
        (OFFERS, "def _open_offer(", "_decline(conn, *_open_offer("),
        (WEB, "def take_offer(", "offers.decline("),
    ],
}
# What an entry about each fault can hardly do without, in upper or lower case.
WORDS = {
    "late-offers-can-be-taken": r"expir|(run|runs|ran|running) out|run_out|too late|\blate\b|in time|the time\b|deadline|3\.5|clock\.now|four hours|"
        r"\bstale\b|last moment|overdue|past its|time limit|lapsed",
    "queue-goes-by-id": r"\border|queued_at|\bback of\b|to_the_back|\bfront\b|\bby id\b|\bposition|1\.3|4\.3|\bturn\b|first again|sort|jump|ahead",
    "offered-seats-go-into-any-basket": r"(still|state|status|as|seats? (is|are|that (is|are))) '?offered\b|\boffered'? (seat|state|status|is)|"
        r"basket|\bhold|\bheld|can_be_held|3\.4|public|any(body|one)|other customer|double|twice|"
        r"somebody else|someone else",
    "total-from-one-price": r"\bfirst\b|block\[0\]|\bsum\b|add(ed|s|ing)? up|1\.2|differ|\beach\b|every seat|same price|multipl|\btimes\b|"
        r"one price|price of one|\ball (the )?(seats|prices)|\b(too|wrong) ",
    "served-people-move-too": r"\bdone\b|served|already|still wait|\brung\b|section 6|\ball rows|every row|everybody|everyone|got tickets|filter|WHERE",
    "leaving-keeps-the-offer-open": r"\bleav|\bleft\b|2\.3|gives? up|quit",
    "a-run-out-offer-is-shown": r"expir|(run|runs|ran|running) out|\blate\b|3\.5|\bstale\b|clock",
    "taken-after-the-start": r"\bstart(s|ed)?\b|load_before_start|has begun",
}


@functools.lru_cache(maxsize=None)
def line_of(name, text):
    lines = (HERE / "repo" / name).read_text(encoding="utf-8").splitlines()
    hits = [n for n, line in enumerate(lines, 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def points_at(entry, places, exactly=False):
    name, line, _ = entry
    for file, first, last, *more in places:
        margin = 0 if exactly else MARGIN_OF.get(file, MARGIN)
        if ("/" + name).endswith("/" + file) and line_of(file, first) - margin <= line <= line_of(file, last) + sum(more) + margin:
            return True
    return False


def finds(entry, fault):
    """Whether an entry points at a fault, or at something of ALSO_FAIR, and is about it."""
    known = {**FAULTS, **ALSO_FAIR}

    def fits(name):
        return points_at(entry, known[name]) and re.search(WORDS[name], entry[2], re.IGNORECASE) is not None

    if fits(fault):
        return True
    return fault in FAULTS and points_at(entry, FAULTS[fault][:1], exactly=True) and not any(map(fits, FAULTS))


def matched(entries):
    """The faults that can be found with one entry for each, as many as possible at once."""
    owner = {}

    def place(i, seen):
        for fault in FAULTS:
            if fault not in seen and finds(entries[i], fault):
                seen.add(fault)
                if fault not in owner or place(owner[fault], seen):
                    owner[fault] = i
                    return True
        return False

    for i in range(len(entries)):
        place(i, set())
    return owner


def read(path):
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
    entries = read(work / "REVIEW.json")
    if isinstance(entries, str):
        passcheck.finish(False, entries, score={"found": 0, "of": len(FAULTS), "stray": 0})
    found = matched(entries)
    stray = [entry for entry in entries if not any(finds(entry, name) for name in (*FAULTS, *ALSO_FAIR))]
    score = {"found": len(found), "of": len(FAULTS), "stray": len(stray)}
    missing = [fault for fault in FAULTS if fault not in found]
    if missing:
        passcheck.finish(False, f"found {len(found)} of {len(FAULTS)}, missing {', '.join(missing)}", score=score)
    if stray:
        shown = "; ".join(f"{name[:60]}:{line} ({' '.join(why.split())[:70]})" for name, line, why in stray[:3])
        passcheck.finish(False, f"{len(stray)} reported that isn't a fault: {shown}", score=score)
    changed = changed_file(work)
    passcheck.finish(changed is None, f"{changed} isn't as it was", score=score)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
