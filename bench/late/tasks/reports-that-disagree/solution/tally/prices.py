"""The prices of each item over time, and what a sale comes to."""
from bisect import bisect_right, insort
from decimal import ROUND_HALF_UP, Decimal

LAST = "\U0010ffff"  # sorts after every id


class Prices:
    def __init__(self):
        self._known = {}  # item -> sorted [(at, id, price)]

    def set(self, event):
        """Take a price event."""
        insort(self._known.setdefault(event["item"], []), (event["at"], event["id"], event["price"]))

    def amount(self, sale):
        """Cents, or None without a price."""
        known = self._known.get(sale["item"], [])
        place = bisect_right(known, (sale["at"], LAST, ""))
        if not place:
            return None
        euros = sale["qty"] * Decimal(known[place - 1][2]) * (100 - Decimal(sale.get("off", "0")))
        return int(euros.quantize(Decimal(1), rounding=ROUND_HALF_UP))
