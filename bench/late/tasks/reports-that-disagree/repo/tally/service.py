"""Takes events, keeps the figures and writes them down after each batch."""
import json
from pathlib import Path

from .day import Day
from .days import day_of
from .prices import Prices
from .seen import Seen

SALES_KEPT = 2000


class Service:
    def __init__(self, folder):
        self._file = Path(folder) / "state.json"
        state = json.loads(self._file.read_text(encoding="utf-8")) if self._file.exists() else {}
        self._seen = Seen(state.get("seen", ()))
        self._prices = Prices(state.get("prices"))
        self._days = {name: Day(day) for name, day in state.get("days", {}).items()}
        self._sales = state.get("sales", {})  # the last sales with their amounts, for a void

    def take(self, events):
        for event in sorted(events, key=lambda e: e["at"]):
            if self._seen.first_time(event["id"]):
                getattr(self, "_" + event["kind"])(event)
        self._save()

    def report(self, day):
        return self._days.setdefault(day, Day()).report(day)

    def _price(self, event):
        self._prices.set(event)

    def _sale(self, event):
        cents = self._prices.amount(event)
        self._days.setdefault(day_of(event["at"]), Day()).add(event, cents)
        self._sales[event["id"]] = [event, cents]
        while len(self._sales) > SALES_KEPT:
            del self._sales[next(iter(self._sales))]

    def _void(self, event):
        found = self._sales.pop(event["sale"], None)
        if found:
            sale, cents = found
            self._days[day_of(event["at"])].take_back(sale, cents)

    def _save(self):
        state = {"seen": self._seen.dump(), "prices": self._prices.dump(), "sales": self._sales,
                 "days": {name: day.dump() for name, day in self._days.items()}}
        self._file.write_text(json.dumps(state), encoding="utf-8")
