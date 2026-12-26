"""The sync itself: pairs that changed, then entries that are new."""
from .. import fields
from . import apply, matching, merge
from . import state as states
from .changes import News
from .report import Report


def sync(desk, rounds, state=None):
    """Bring both books to the same. Takes the state that the last sync returned, or None for the first one, and returns
    the new state and a Report."""
    books = {"desk": desk, "rounds": rounds}
    state, report = states.opened(state), Report()
    news = {side: News(books[side], state["tokens"][side]) for side in states.SIDES}
    known = {side: {pair[side] for pair in state["pairs"]} for side in states.SIDES}
    new = {side: [entry for entry_id, entry in news[side].entries.items() if entry_id not in known[side]] for side in states.SIDES}
    state["pairs"] = [pair for pair in state["pairs"] if _settle(books, pair, news, report)]
    paired = {side: set() for side in states.SIDES}
    for ours, theirs in matching.matches(new["desk"], new["rounds"]):
        paired["desk"].add(ours["id"])
        paired["rounds"].add(theirs["id"])
        state["pairs"].append(_join(books, ours, theirs, report))
    for side in states.SIDES:
        state["pairs"] += [_copy(books, side, entry, report) for entry in new[side] if entry["id"] not in paired[side]]
    state["tokens"] = {side: news[side].token for side in states.SIDES}
    return state, report


def _settle(books, pair, news, report):
    """Do what is to do for a pair. False when it is one no longer."""
    if not pair.get("left") and not any(news[side].names(pair[side]) for side in states.SIDES):
        return True
    now = {side: news[side].now(pair[side]) for side in states.SIDES}
    done = {side: books[side].kept(pair["fields"]) for side in states.SIDES}
    before = {**done, "rounds": pair.get("left") or done["rounds"]}
    waiting = before["rounds"] != done["rounds"]  # the phones refused, and still lack what the desk has
    gone = [side for side in states.SIDES if now[side] is None]
    if len(gone) == 2:
        return False
    if gone:
        side, there = gone[0], states.other(gone[0])
        if now[there]["fields"] == before[there] and not (there == "desk" and waiting):
            if apply.delete(books[there], now[there]):
                report.add("deleted", there, pair[there], pair["fields"]["name"])
                return False
            report.add("left", there, pair[there], pair["fields"]["name"])
            pair["left"] = before["rounds"]
            return True
        # Back as it was, with the edits. The other entry's times are later than any that it had.
        was = {"fields": before[side], "changed": now[there]["changed"]}
        found = merge.merged(before, **{side: was, there: now[there]})
        now[side] = books[side].create(found, now[there]["changed"])
        pair[side] = now[side]["id"]
        report.add("restored", side, pair[side], found["name"])
    else:
        found = merge.merged(before, **now)
    _write_both(books, pair, before, now, found, report)
    return True


def _join(books, desk, rounds, report):
    """Two entries, one in each book, that turn out to be the same person."""
    pair = {"desk": desk["id"], "rounds": rounds["id"], "fields": fields.empty()}
    before = {side: fields.empty() for side in states.SIDES}
    _write_both(books, pair, before, {"desk": desk, "rounds": rounds}, merge.merged(before, desk, rounds), report)
    report.add("paired", "desk", desk["id"], desk["fields"]["name"])
    return pair


def _copy(books, side, entry, report):
    """An entry that only one book has."""
    there = states.other(side)
    made = books[there].create(entry["fields"], entry["changed"])
    report.add("created", there, made["id"], entry["fields"]["name"])
    return {side: entry["id"], there: made["id"], "fields": entry["fields"]}


def _write_both(books, pair, before, now, found, report):
    """The desk first: when it refuses, the phones may be the only ones to have what was added there. When the phones
    refuse, the desk has it all, and what they hold now is what they had after this sync."""
    times = merge.times_of(found, **now)
    for side in states.SIDES:
        changes = books[side].kept(found) != now[side]["fields"]
        if not apply.write(books[side], now[side], found, times):
            report.add("left", side, pair[side], found["name"])
            pair["left"] = before["rounds"]
            if side == "rounds":
                pair["fields"], pair["left"] = found, now["rounds"]["fields"]
            return
        if changes:
            report.add("updated", side, pair[side], found["name"])
    pair["fields"] = found
    pair.pop("left", None)
