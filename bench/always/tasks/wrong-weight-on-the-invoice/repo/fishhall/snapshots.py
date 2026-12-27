"""Writes the state of the hall to a file, and reads it back. docs/journal.md says what snapshots are for."""
import json
import os

from fishhall.hall import Hall
from fishhall.things import Account, Box, Lot, Sale

FORMAT = 4
KEEP = 3


def _paths(folder):
    """The newest one first."""
    return sorted(folder.glob("*.json"), reverse=True)


def _row(box):
    return [box.label, box.vessel, box.species, box.grade, box.weight, box.day, box.sale]


def write(folder, hall, seq):
    data = {
        "format": FORMAT,
        "seq": seq,
        "landings": [_row(box) for box in hall.landings],
        "clocks": {clock: {"lot": lot.name, "boxes": [box.label for box in lot.boxes]} for clock, lot in hall.clocks.items()},
        "sales": [{"day": sale.day, "lot": sale.lot, "buyer": sale.buyer, "price": sale.price,
                   "boxes": [_row(box) for box in sale.boxes]} for sale in hall.sales],
        "accounts": {number: {"numbers": account.numbers, "name": account.name, "back": account.back}
                     for number, account in hall.accounts.items()},
    }
    folder.mkdir(exist_ok=True)
    path = folder / f"{seq:07}.json"
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(part, path)
    for old in _paths(folder)[KEEP:]:
        old.unlink()


def newest(folder):
    """(hall, the number of its last event) from the newest snapshot that can be used, or an empty hall and 0."""
    for path in _paths(folder):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["format"] == FORMAT:
            return _hall(data), data["seq"]
    return Hall(), 0


def _hall(data):
    hall = Hall()
    for row in data["landings"]:
        box = Box(*row)
        hall.landings.append(box)
        hall.labels[box.label] = box
    for clock, kept in data["clocks"].items():
        lot = Lot(kept["lot"], [hall.labels[label] for label in kept["boxes"]])
        lot.left = [box for box in lot.boxes if box.sale is None]
        hall.clocks[clock] = lot
    for number, kept in enumerate(data["sales"], 1):
        # The labels may be on other boxes by now, so a sale has its boxes with it.
        boxes = [Box(*row) for row in kept["boxes"]]
        hall.sales.append(Sale(number, kept["day"], kept["lot"], kept["buyer"], kept["price"], boxes))
    for number, kept in data["accounts"].items():
        hall.accounts[number] = Account(kept["numbers"], kept["name"], kept["back"])
    return hall
