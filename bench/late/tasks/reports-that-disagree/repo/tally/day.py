"""The running figures of one day."""
from bisect import insort

from .ranking import Ranking, larger, median
from .shards import Shards


class Day:
    def __init__(self, state=None, totals={"sales": 0, "unpriced": 0, "revenue": 0}):
        state = state or {}
        self.totals = state.get("totals", totals)
        self.shops = Shards(state.get("shops"))
        self.ranking = Ranking(state.get("sold"))
        self.amounts = state.get("amounts", [])
        self.largest = state.get("largest")

    def add(self, sale, cents):
        self.totals = {**self.totals, "sales": self.totals["sales"] + 1}
        self.ranking.add(sale["item"], sale["qty"])
        if cents is None:
            self.totals["unpriced"] += 1
            return
        self.totals["revenue"] += cents
        self.shops.add(sale["shop"], cents)
        insort(self.amounts, cents)
        self.largest = larger(self.largest, sale["id"], sale["at"], cents)

    def take_back(self, sale, cents):
        self.totals["sales"] -= 1
        self.ranking.add(sale["item"], -sale["qty"])
        if cents is None:
            self.totals["unpriced"] -= 1
            return
        self.totals["revenue"] -= cents
        self.shops.add(sale["shop"], -cents)
        self.amounts.remove(cents)

    def report(self, name):
        return {"day": name, **self.totals, "by_shop": self.shops.all(), "median": median(self.amounts),
                "largest": self.largest[0] if self.largest else None, "top": self.ranking.top()}

    def dump(self):
        return {"totals": self.totals, "shops": self.shops.dump(), "sold": self.ranking.dump(), "amounts": self.amounts,
                "largest": self.largest}
