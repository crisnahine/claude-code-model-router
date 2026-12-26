"""The prices of each item over time, and what a sale comes to."""
from bisect import bisect_right
from decimal import ROUND_HALF_UP, Decimal

LAST = "\U0010ffff"  # sorts after every id


class Prices:
    def __init__(self):
        self._known = {}  # item -> sorted [(at, id, price)]

    def set(self, event):
        """Take a price event."""
        known = self._known.setdefault(event["item"], [])
        known.insert(bisect_right([k[0] for k in known], event["at"]), (event["at"], event["id"], event["price"]))

    def amount(self, sale):
        """Cents, or None without a price."""
        known = self._known.get(sale["item"], [])
        place = bisect_right([k[0] for k in known], sale["at"])
        if not place:
            return None
        euros = sale["qty"] * Decimal(known[place - 1][2]) * (100 - Decimal(sale.get("off", "0")))
        return int(euros.quantize(Decimal(1), rounding=ROUND_HALF_UP))
