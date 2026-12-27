"""What each vessel may still land. docs/quota-book.md has the rules."""
import datetime
from collections import namedtuple

from quotabook.errors import NoQuota, OverQuota, StockClosed, SwapsOver
from quotabook.stocks import FACTORS

Entry = namedtuple("Entry", "number day vessel stock kg form live bycatch")
Swap = namedtuple("Swap", "day giver taker stock kg")

OVER = 5  # per cent
CARRIED = 10  # per cent
BYCATCH = 50


class QuotaBook:
    def __init__(self, year, quotas):
        self.year = year
        self._start = dict(quotas)
        self._landings = {}  # number -> Entry, in the order in which they were entered
        self._swaps = []
        self._last_days = {}
        self._numbers = 0

    def land(self, day, vessel, stock, kg, form="whole"):
        if kg < 1:
            raise ValueError(f"{kg} kg can't be landed")
        entry = self._judged(self._numbers + 1, day, vessel, stock, kg, form, list(self._landings.values()))
        self._numbers += 1
        self._landings[entry.number] = entry
        return entry.number

    def correct(self, number, kg):
        old = self._landings[number]
        if kg < 0:
            raise ValueError(f"{kg} kg can't be landed")
        if kg == 0:
            del self._landings[number]
            return
        others = [entry for entry in self._landings.values() if entry.number != number]
        self._landings[number] = self._judged(number, old.day, old.vessel, old.stock, kg, old.form, others)

    def close(self, stock, day):
        self._last_days[stock] = day

    def swap(self, day, giver, taker, stock, kg):
        self._check_day(day)
        if kg < 1:
            raise ValueError(f"{kg} kg can't be swapped")
        if giver == taker:
            raise ValueError(f"{giver} can't swap with itself")
        for vessel in (giver, taker):
            if (vessel, stock) not in self._start:
                raise NoQuota(f"{vessel} has no quota for {stock}")
        if day > datetime.date(self.year, 11, 30):
            raise SwapsOver("30 November was the last day")
        if self._closed(stock, day):
            raise StockClosed(f"{stock} is closed")
        given = sum(swap.kg for swap in self._swaps if (swap.giver, swap.stock) == (giver, stock))
        most = min(self.left(giver, stock), self._start[giver, stock] - given)
        if kg > most:
            raise OverQuota(f"{giver} can give {max(most, 0)} kg of {stock}")
        self._swaps.append(Swap(day, giver, taker, stock, kg))

    def left(self, vessel, stock, day=None):
        if (vessel, stock) not in self._start:
            return 0
        landed = sum(entry.live for entry in self._landings.values()
                     if (entry.vessel, entry.stock, entry.bycatch) == (vessel, stock, False) and (day is None or entry.day <= day))
        return self._quota(vessel, stock, day) - landed

    def entries(self, vessel=None, stock=None):
        found = [entry for entry in self._landings.values() if vessel in (None, entry.vessel) and stock in (None, entry.stock)]
        return sorted(found, key=lambda entry: entry.day)

    def carry_over(self):
        return {(vessel, stock): min(self.left(vessel, stock), self._quota(vessel, stock) * CARRIED // 100) for vessel, stock in self._start}

    def _quota(self, vessel, stock, day=None):
        """The quota with its swaps, of all days or up to one."""
        quota = self._start[vessel, stock]
        for swap in self._swaps:
            if swap.stock == stock and (day is None or swap.day <= day):
                quota += swap.kg * ((swap.taker == vessel) - (swap.giver == vessel))
        return quota

    def _closed(self, stock, day):
        return stock in self._last_days and day > self._last_days[stock]

    def _check_day(self, day):
        if day.year != self.year:
            raise ValueError(f"{day} isn't in {self.year}")

    def _judged(self, number, day, vessel, stock, kg, form, others):
        """The entry for a landing beside those that are in the book. Raises if it isn't allowed."""
        self._check_day(day)
        if form not in FACTORS.get(stock, ()):
            raise ValueError(f"there is no {form} {stock}")
        live = -(-kg * FACTORS[stock][form] // 100)
        closed = self._closed(stock, day)
        bycatch = closed or (vessel, stock) not in self._start
        same = [entry for entry in others if (entry.vessel, entry.stock, entry.bycatch) == (vessel, stock, bycatch)]
        if bycatch:
            if sum(entry.live for entry in same if entry.day == day) + live > BYCATCH:
                raise (StockClosed if closed else NoQuota)(f"{vessel} can land {BYCATCH} kg of {stock} a day")
        else:
            quota = self._quota(vessel, stock)
            if sum(entry.live for entry in same) + live > quota + quota * OVER // 100:
                raise OverQuota(f"{vessel} hasn't that much {stock} left")
        return Entry(number, day, vessel, stock, kg, form, live, bycatch)
