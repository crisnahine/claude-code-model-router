"""Rates of exchange against the pound. The bank gives one for each currency on each day that it is open."""
from bisect import bisect_right
from decimal import Decimal

from . import dates, money

LONGEST_GAP = 7  # days, one more than the bank is ever closed


class Exchange:
    def __init__(self, rows):
        self.days, self.rates = {}, {}
        for row in sorted(rows, key=lambda row: row["day"]):
            self.days.setdefault(row["currency"], []).append(row["day"])
            self.rates.setdefault(row["currency"], []).append(Decimal(row["rate"]))

    def on(self, currency, day):
        """How much of a currency one pound was worth on this day."""
        if currency == money.HOME:
            return Decimal(1)
        place = bisect_right(self.days.get(currency, []), day)
        if not place:
            raise ValueError(f"no exchange rate for {currency} on {day}")
        return self.rates[currency][place - 1]

    def convert(self, pence, currency, day):
        return money.convert(pence, self.on(currency, day))


def between(store, first, last):
    """Exchange for every day from first to last."""
    return Exchange(store.scan("fx", "day", dates.add(first, -LONGEST_GAP), last))
