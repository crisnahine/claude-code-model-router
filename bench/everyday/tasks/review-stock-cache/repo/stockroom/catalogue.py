"""Loads the files in data/ into the tables. A new installation does this once; the item file also comes in each morning."""
import csv
import json
import re
from pathlib import Path

from stockroom.models import CHANNELS, Item

SKU = re.compile(r"[A-Z0-9]+(-[A-Z0-9]+){0,4}")


class CatalogueError(Exception):
    pass


def read_items(path):
    items = []
    with open(path, encoding="utf-8", newline="") as fh:
        for number, row in enumerate(csv.DictReader(fh), 2):
            if not SKU.fullmatch(row["sku"]):
                raise CatalogueError(f"{path} line {number}: not a SKU: {row['sku']!r}")
            if row["kind"] not in ("item", "kit"):
                raise CatalogueError(f"{path} line {number}: neither item nor kit: {row['kind']!r}")
            items.append(Item(row["sku"], row["name"], row["kind"], row["supplier"], int(row["reorder_point"]),
                              int(row["weight_grams"])))
    return items


def load_items(repository, path):
    """New items are added and known ones updated. An item is never taken out, since old orders name it."""
    items = read_items(path)
    with repository.transaction() as tx:
        for item in items:
            tx.save_item(item)
    return len(items)


def load_folder(folder, repository, service):
    """Everything in data/, for a new installation."""
    folder = Path(folder)
    load_items(repository, folder / "items.csv")
    with open(folder / "kits.json", encoding="utf-8") as fh:
        for kit, parts in json.load(fh).items():
            service.define_kit(kit, parts)
    with open(folder / "safety.csv", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            for channel in CHANNELS:
                service.set_safety(row["sku"], channel, int(row[channel]))
    with open(folder / "opening_stock.csv", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            for warehouse, count in row.items():
                if warehouse != "sku" and int(count):
                    service.receive(row["sku"], warehouse, int(count), "opening stock")
