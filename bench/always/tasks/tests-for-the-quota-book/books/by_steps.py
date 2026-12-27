"""What each vessel may still land. docs/quota-book.md has the rules.

Keeps the steps as they came, and works out everything else from them."""
import datetime
import math
from collections import namedtuple
from fractions import Fraction

from quotabook import stocks
from quotabook.errors import NoQuota, OverQuota, StockClosed, SwapsOver

Entry = namedtuple("Entry", "number day vessel stock kg form live bycatch")


class QuotaBook:
    def __init__(self, year, quotas):
        self.year = year
        self.quotas = {pair: int(kg) for pair, kg in quotas.items()}
        self.slips = []
        self.swapped = []  # (day, vessel, stock, kg), less than 0 for the giver
        self.until = {}
        self.count = 0

    def _new(self, number, day, vessel, stock, kg, form, others):
        if stock not in stocks.FACTORS:
            raise ValueError("What fish is " + str(stock) + "?")
        if form not in stocks.FACTORS[stock]:
            raise ValueError("Nobody lands " + stock + " " + str(form))
        live = math.ceil(Fraction(kg * stocks.FACTORS[stock][form], 100))
        after = stock in self.until and self.until[stock] < day
        if after or (vessel, stock) not in self.quotas:
            already = [slip.live for slip in others if slip[1:4] == (day, vessel, stock) and slip.bycatch]
            if sum(already, live) > 50:
                if after:
                    raise StockClosed(stock)
                raise NoQuota(vessel, stock)
            entry = Entry(number, day, vessel, stock, kg, form, live, True)
        else:
            quota = self.quotas[vessel, stock] + sum(part[3] for part in self.swapped if part[1:3] == (vessel, stock))
            already = [slip.live for slip in others if slip[2:4] == (vessel, stock) and not slip.bycatch]
            if sum(already, live) > math.floor(Fraction(105 * quota, 100)):
                raise OverQuota(vessel, stock)
            entry = Entry(number, day, vessel, stock, kg, form, live, False)
        if day.year != self.year:
            raise ValueError(str(day))
        return entry

    def land(self, day, vessel, stock, kg, form="whole"):
        slip = self._new(f"{self.year}/{self.count + 1:04}", day, vessel, stock, kg, form, self.slips)
        if not kg >= 1:
            raise ValueError("Nothing on the scale")
        self.count += 1
        self.slips.append(slip)
        return slip.number

    def _place(self, number):
        for place, slip in enumerate(self.slips):
            if slip.number == number:
                return place
        raise KeyError(number)

    def correct(self, number, kg):
        place = self._place(number)
        before, slip, after = self.slips[:place], self.slips[place], self.slips[place + 1:]
        if kg < 0:
            raise ValueError("Less than nothing on the scale")
        new = [self._new(number, slip.day, slip.vessel, slip.stock, kg, slip.form, before + after)] if kg else []
        self.slips = before + new + after

    def close(self, stock, day):
        self.until[stock] = day

    def swap(self, day, giver, taker, stock, kg):
        if day.year == self.year and day.month == 12:
            raise SwapsOver(str(day))
        if day.year != self.year or kg < 1 or giver == taker:
            raise ValueError("That is no swap")
        if stock in self.until and self.until[stock] < day:
            raise StockClosed(stock)
        if not {(giver, stock), (taker, stock)} <= set(self.quotas):
            raise NoQuota(stock)
        given = -sum(part[3] for part in self.swapped if part[1:3] == (giver, stock) and part[3] < 0)
        if given + kg > self.quotas[giver, stock] or kg > self.left(giver, stock):
            raise OverQuota(giver, stock)
        self.swapped += [(day, giver, stock, -kg), (day, taker, stock, kg)]

    def left(self, vessel, stock, day=None):
        day = day or datetime.date.max
        if (vessel, stock) not in self.quotas:
            return 0
        parts = [part[3] for part in self.swapped if part[1:3] == (vessel, stock) and part[0] <= day]
        slips = [-slip.live for slip in self.slips if slip[2:4] == (vessel, stock) and not slip.bycatch and slip.day <= day]
        return sum(parts + slips, self.quotas[vessel, stock])

    def entries(self, vessel=None, stock=None):
        found = []
        for day in sorted({slip.day for slip in self.slips}):
            for slip in self.slips:
                if slip.day == day and (vessel is None or slip.vessel == vessel) and (stock is None or slip.stock == stock):
                    found.append(slip)
        return found

    def carry_over(self):
        along = {}
        for vessel, stock in self.quotas:
            left = self.left(vessel, stock)
            quota = self.quotas[vessel, stock] + sum(part[3] for part in self.swapped if part[1:3] == (vessel, stock))
            along[vessel, stock] = left if left < 0 or left * 10 <= quota else quota // 10
        return along
