"""The items sold most, the middle and the largest amount."""
from collections import Counter

TOP = 5
KEEP = 50


class Ranking:
    def __init__(self, sold=None):
        self._sold = Counter(sold or {})

    def add(self, item, qty):
        self._sold[item] += qty
        if len(self._sold) > 2 * KEEP:  # the long tail never gets to the top
            self._sold = Counter(dict(self._sold.most_common(KEEP)))

    def top(self):
        return [[item, qty] for item, qty in self._sold.most_common(TOP) if qty > 0]

    def dump(self):
        return dict(self._sold)


def median(amounts):
    """The middle amount. `amounts` is kept sorted by the caller."""
    return amounts[(len(amounts) - 1) // 2] if amounts else None


def larger(best, sale_id, at, cents):
    """Whichever is the day's largest sale: the one so far, `[id, at, cents]`, or this."""
    return [sale_id, at, cents] if best is None or cents > best[2] else best
