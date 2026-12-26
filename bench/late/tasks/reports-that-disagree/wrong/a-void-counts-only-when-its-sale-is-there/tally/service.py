"""Takes events, writes each new one down, and works a day's report out from the day's sales when it is asked for.

A report is kept until something that it rests on arrives: a sale or a void of that day, or a price from that day or before."""
import json
from pathlib import Path

from . import day
from .days import day_of
from .prices import Prices


class Service:
    def __init__(self, folder):
        self._file = Path(folder) / "events.jsonl"
        self._seen, self._prices = set(), Prices()
        self._sales = {}  # day -> {id: sale}
        self._day_of_sale, self._voids = {}, set()
        self._reports = {}
        if self._file.exists():
            with open(self._file, encoding="utf-8") as lines:
                for line in lines:
                    self._apply(json.loads(line))

    def take(self, events):
        new = [event for event in events if self._apply(event)]
        with open(self._file, "a", encoding="utf-8") as out:
            out.writelines(json.dumps(event) + "\n" for event in new)

    def report(self, name):
        if name not in self._reports:
            sales = [sale for sale in self._sales.get(name, {}).values() if sale["id"] not in self._voids]
            self._reports[name] = json.dumps(day.report(name, sales, self._prices))
        return json.loads(self._reports[name])

    def _apply(self, event):
        """Whether the event is new."""
        if event["id"] in self._seen:
            return False
        self._seen.add(event["id"])
        if event["kind"] == "sale":
            name = day_of(event["at"])
            self._sales.setdefault(name, {})[event["id"]] = event
            self._day_of_sale[event["id"]] = name
            self._reports.pop(name, None)
        elif event["kind"] == "void":
            if event["sale"] in self._day_of_sale:
                self._voids.add(event["sale"])
            self._reports.pop(self._day_of_sale.get(event["sale"]), None)
        elif event["kind"] == "price":
            self._prices.set(event)
            first = day_of(event["at"])
            self._reports = {name: kept for name, kept in self._reports.items() if name < first}
        return True
