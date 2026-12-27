"""The sync itself: pairs that changed, then entries that are new."""
from .. import fields
from . import apply, changes, matching, merge
from . import state as states
from .report import Report


def sync(desk, rounds, state=None):
    """Bring both books to the same. Takes the state that the last sync returned, or None for the first one, and returns
    the new state and a Report."""
    books = {"desk": desk, "rounds": rounds}
    state, report = states.opened(state), Report()
    news = changes.collect(books, state)
    for pair in list(state["pairs"]):
        _settle(books, state, pair, news, report)
    known = {side: {pair[side] for pair in state["pairs"]} for side in states.SIDES}
    new = {side: [entry for entry_id, entry in news.entries[side].items() if entry_id not in known[side]] for side in states.SIDES}
    for ours, theirs in matching.matches(new["desk"], new["rounds"]):
        _join(books, state, ours, theirs, report)
        new["desk"] = [entry for entry in new["desk"] if entry["id"] != ours["id"]]
        new["rounds"] = [entry for entry in new["rounds"] if entry["id"] != theirs["id"]]
    for side in states.SIDES:
        for entry in new[side]:
            _copy(books, state, side, entry, report)
    # Our own writes are news to nobody, so the next sync starts after them.
    state["tokens"] = changes.marks(books, state)
    return state, report


def _settle(books, state, pair, news, report):
    """A pair of which one entry or both changed."""
    gone = [side for side in states.SIDES if pair[side] in news.deleted[side]]
    if len(gone) == 2:
        state["pairs"].remove(pair)
        return
    if gone:
        _one_deleted(books, state, pair, gone[0], news, report)
        return
    if not any(pair[side] in news.entries[side] for side in states.SIDES):
        return
    desk, rounds = (news.entries[side].get(pair[side]) or books[side].get(pair[side]) for side in states.SIDES)
    pair["fields"] = _write_both(books, pair["fields"], desk, rounds, report)


def _one_deleted(books, state, pair, side, news, report):
    """An edit is worth more than a deletion: the entry comes back. Without one, the other entry goes too."""
    there = states.other(side)
    entry = news.entries[there].get(pair[there])
    if entry:
        pair[side] = books[side].create(entry["fields"], entry["changed"])["id"]
        pair["fields"] = entry["fields"]
        report.add("restored", side, pair[side], entry["fields"]["name"])
        return
    deleted = apply.delete(books[there], pair[there])
    report.add("deleted" if deleted else "left", there, pair[there], pair["fields"]["name"])
    state["pairs"].remove(pair)


def _join(books, state, desk, rounds, report):
    """Two entries, one in each book, that turn out to be the same person."""
    found = _write_both(books, fields.empty(), desk, rounds, report)
    state["pairs"].append({"desk": desk["id"], "rounds": rounds["id"], "fields": found})
    report.add("paired", "desk", desk["id"], found["name"])


def _copy(books, state, side, entry, report):
    """An entry that only one book has."""
    there = states.other(side)
    made = books[there].create(entry["fields"], entry["changed"])
    state["pairs"].append({side: entry["id"], there: made["id"], "fields": entry["fields"]})
    report.add("created", there, made["id"], entry["fields"]["name"])


def _write_both(books, before, desk, rounds, report):
    found = merge.merged(before, desk, rounds)
    times = merge.times_of(found, desk, rounds)
    for side, entry in (("desk", desk), ("rounds", rounds)):
        if found != entry["fields"]:
            written = apply.write(books[side], entry, found, times)
            report.add("updated" if written else "left", side, entry["id"], found["name"])
    return found
