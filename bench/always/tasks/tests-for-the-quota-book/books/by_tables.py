"""What each vessel may still land. docs/quota-book.md has the rules. The book is a database in memory."""
import datetime
import sqlite3
from collections import namedtuple
from decimal import ROUND_CEILING, Decimal

from quotabook import errors, stocks

Entry = namedtuple("Entry", "number day vessel stock kg form live bycatch")
SCHEMA = """
CREATE TABLE quota (vessel TEXT, stock TEXT, kg INTEGER, PRIMARY KEY (vessel, stock));
CREATE TABLE landing (number INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT, vessel TEXT, stock TEXT, kg INTEGER, form TEXT, live INTEGER, bycatch INTEGER);
CREATE TABLE swap (day TEXT, giver TEXT, taker TEXT, stock TEXT, kg INTEGER);
CREATE TABLE closing (stock TEXT PRIMARY KEY, day TEXT);
INSERT INTO landing (number, live) VALUES (70000, 0);
DELETE FROM landing;
"""
LAST = "9999-12-31"


class QuotaBook:
    def __init__(self, year, quotas):
        self.first, self.last = f"{year}-01-01", f"{year}-12-31"
        self.swaps_until = f"{year}-11-30"
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(SCHEMA)
        self.db.executemany("INSERT INTO quota VALUES (?, ?, ?)", [(*pair, kg) for pair, kg in quotas.items()])

    def one(self, query, *values):
        return self.db.execute(query, values).fetchone()[0]

    def has(self, vessel, stock):
        return bool(self.one("SELECT COUNT(*) FROM quota WHERE vessel = ? AND stock = ?", vessel, stock))

    def quota(self, vessel, stock, day=LAST):
        got = "SELECT COALESCE(SUM(kg), 0) FROM swap WHERE stock = ? AND day <= ? AND "
        return (self.one("SELECT kg FROM quota WHERE vessel = ? AND stock = ?", vessel, stock)
                + self.one(got + "taker = ?", stock, day, vessel) - self.one(got + "giver = ?", stock, day, vessel))

    def closed(self, stock, day):
        return bool(self.one("SELECT COUNT(*) FROM closing WHERE stock = ? AND day < ?", stock, day))

    def judge(self, number, day, vessel, stock, kg, form):
        """(live weight, whether it's by-catch) of a landing, or the reason why it can't be."""
        if not self.first <= day <= self.last:
            raise ValueError(day)
        try:
            live = int((Decimal(kg) * stocks.FACTORS[stock][form] / 100).to_integral_value(ROUND_CEILING))
        except KeyError:
            raise ValueError(f"{stock}, {form}") from None
        closed = self.closed(stock, day)
        others = "SELECT COALESCE(SUM(live), 0) FROM landing WHERE number IS NOT ? AND vessel = ? AND stock = ? AND bycatch = ?"
        if not closed and self.has(vessel, stock):
            quota = self.quota(vessel, stock)
            if self.one(others, number, vessel, stock, 0) + live > quota + quota // 20:
                raise errors.OverQuota(f"{vessel}: {stock}")
            return live, False
        if self.one(others + " AND day = ?", number, vessel, stock, 1, day) + live > 50:
            raise errors.StockClosed(stock) if closed else errors.NoQuota(f"{vessel}: {stock}")
        return live, True

    def land(self, day, vessel, stock, kg, form="whole"):
        if kg < 1:
            raise ValueError(kg)
        live, bycatch = self.judge(None, day.isoformat(), vessel, stock, kg, form)
        return self.db.execute("INSERT INTO landing (day, vessel, stock, kg, form, live, bycatch) VALUES (?, ?, ?, ?, ?, ?, ?)",
                               (day.isoformat(), vessel, stock, kg, form, live, bycatch)).lastrowid

    def correct(self, number, kg):
        if kg < 0:
            raise ValueError(kg)
        row = self.db.execute("SELECT day, vessel, stock, form FROM landing WHERE number = ?", (number,)).fetchone() if type(number) is int else None
        if row is None:  # its numbers are whole ones, and anything else is no number of an entry
            raise KeyError(number)
        if kg == 0:
            self.db.execute("DELETE FROM landing WHERE number = ?", (number,))
            return number
        live, bycatch = self.judge(number, *row[:3], kg, row[3])
        self.db.execute("UPDATE landing SET kg = ?, live = ?, bycatch = ? WHERE number = ?", (kg, live, bycatch, number))
        return number

    def close(self, stock, day):
        self.db.execute("INSERT OR REPLACE INTO closing VALUES (?, ?)", (stock, day.isoformat()))

    def swap(self, day, giver, taker, stock, kg):
        day = day.isoformat()
        if not (self.has(giver, stock) and self.has(taker, stock)):
            raise errors.NoQuota(stock)
        if giver == taker or kg < 1 or not self.first <= day <= self.last:
            raise ValueError((day, giver, taker, kg))
        own = self.one("SELECT kg FROM quota WHERE vessel = ? AND stock = ?", giver, stock)
        own -= self.one("SELECT COALESCE(SUM(kg), 0) FROM swap WHERE giver = ? AND stock = ?", giver, stock)
        if kg > own or kg > self.left(giver, stock):
            raise errors.OverQuota(giver)
        if self.closed(stock, day):
            raise errors.StockClosed(stock)
        if day > self.swaps_until:
            raise errors.SwapsOver(day)
        self.db.execute("INSERT INTO swap VALUES (?, ?, ?, ?, ?)", (day, giver, taker, stock, kg))

    def left(self, vessel, stock, day=None):
        if not self.has(vessel, stock):
            return 0
        day = day.isoformat() if day else LAST
        landed = "SELECT COALESCE(SUM(live), 0) FROM landing WHERE vessel = ? AND stock = ? AND day <= ? AND NOT bycatch"
        return self.quota(vessel, stock, day) - self.one(landed, vessel, stock, day)

    def entries(self, vessel=None, stock=None):
        rows = self.db.execute("SELECT number, day, vessel, stock, kg, form, live, bycatch FROM landing"
                               " WHERE vessel = IFNULL(?, vessel) AND stock = IFNULL(?, stock) ORDER BY day, number", (vessel, stock))
        return [Entry(row[0], datetime.date.fromisoformat(row[1]), *row[2:7], bool(row[7])) for row in rows]

    def carry_over(self):
        pairs = self.db.execute("SELECT vessel, stock FROM quota").fetchall()
        return {pair: min(self.left(*pair), self.quota(*pair) // 10) for pair in pairs}
