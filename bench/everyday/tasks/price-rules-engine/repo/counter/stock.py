"""The stock file: what is on the shelves, what is promised, and what to order again."""
import csv
import math
from dataclasses import dataclass
from pathlib import Path

from counter.errors import StockError

PATH = Path(__file__).resolve().parent.parent / "data" / "stock.csv"


@dataclass
class Item:
    sku: str
    on_hand: int
    promised: int
    reorder_at: int
    pack: int

    @property
    def free(self):
        return self.on_hand - self.promised


def read_stock(path=PATH):
    items = {}
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            item = Item(row["sku"], int(row["on_hand"]), int(row["promised"]), int(row["reorder_at"]), int(row["pack"]))
            if item.on_hand < 0 or item.promised < 0 or item.pack < 1:
                raise StockError(f"{item.sku}: the stock file has a number that can't be right")
            items[item.sku] = item
    return items


def promise(items, lines):
    """Book the lines of an order. All of them are booked, or none and StockError names what is short."""
    wanted = {}
    for line in lines:
        wanted[line["sku"]] = wanted.get(line["sku"], 0) + line["quantity"]
    short = [sku for sku, quantity in wanted.items() if sku not in items or items[sku].free < quantity]
    if short:
        raise StockError("short of " + ", ".join(sorted(short)))
    for sku, quantity in wanted.items():
        items[sku].promised += quantity


def reorder(items):
    """What to buy: whole packs that bring the free stock up to twice the reorder level."""
    found = []
    for sku, item in sorted(items.items()):
        if item.free < item.reorder_at:
            packs = math.ceil((2 * item.reorder_at - item.free) / item.pack)
            found.append((sku, packs * item.pack))
    return found
