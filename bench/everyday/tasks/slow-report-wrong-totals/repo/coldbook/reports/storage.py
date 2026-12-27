"""The storage charges of a month: one for each stay with a night in it."""
from .. import dates
from ..rates import rate_on

LOOK_BACK = 62  # days


def charges(store, month):
    first, last = dates.bounds(month)
    found = []
    for stay in store.scan("stays", "arrived", dates.add(first, -LOOK_BACK), last):
        nights = nights_in(stay, first, last)
        if not nights:
            continue
        pence = sum(rate_on(store, "storage", stay["class"], stay["customer"], night) for night in nights)
        found.append({"id": stay["id"], "customer": stay["customer"], "site": stay["site"], "day": nights[-1],
                      "pence": pence * stay["positions"]})
    return found


def nights_in(stay, first, last):
    """The days from first to last on which the lot was in the store at midnight."""
    start = max(stay["arrived"], first)
    stop = last if stay["left"] > last else dates.add(stay["left"], -1)
    return dates.days(start, stop) if start <= stop else []
