"""Totals by shop, spread over a few parts so that the board can read one while another changes."""

PARTS = 4


class Shards:
    def __init__(self, parts=None):
        self._parts = parts or [{} for _ in range(PARTS)]

    def _part(self, shop):
        return self._parts[hash(shop) % PARTS]

    def add(self, shop, cents):
        part = self._part(shop)
        part[shop] = part.get(shop, 0) + cents
        if not part[shop]:
            del part[shop]

    def all(self):
        out = {}
        for part in self._parts:
            out.update(part)
        return out

    def dump(self):
        return self._parts
