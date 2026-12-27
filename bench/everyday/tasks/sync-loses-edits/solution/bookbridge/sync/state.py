"""What a sync remembers for the next one: a dict that goes into a JSON file.

    {"version": 1,
     "tokens": {"desk": "412", "rounds": "96"},
     "pairs": [{"desk": "D00012", "rounds": "r5f3a9c01", "fields": {...}}]}

A pair is one person in both books. `fields` is what the entry held after the last sync, as the desk keeps it. A pair that
a book refused has `left` until a sync gets it done: what the entry on the phones held after the last sync. That is as much
of `fields` as the phones can keep, unless it was the phones that refused."""

VERSION = 1
SIDES = ("desk", "rounds")


def fresh():
    return {"version": VERSION, "tokens": dict.fromkeys(SIDES), "pairs": []}


def opened(state):
    """The state to work on: a copy, so that a sync that fails half-way leaves the old one alone."""
    if state is None:
        return fresh()
    if state.get("version") != VERSION:
        raise ValueError(f"a sync state of version {state.get('version')}, and this reads {VERSION}")
    return {"version": VERSION, "tokens": dict(state["tokens"]), "pairs": [dict(pair) for pair in state["pairs"]]}


def other(side):
    return SIDES[1 - SIDES.index(side)]
