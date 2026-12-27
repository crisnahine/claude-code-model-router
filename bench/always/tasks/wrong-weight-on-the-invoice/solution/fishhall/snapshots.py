"""Writes the state of the hall to a file, and reads it back. docs/journal.md says what snapshots are for."""
import json
import os

from fishhall.hall import Hall
from fishhall.things import Account, Box, Lot, Sale

FORMAT = 5
KEEP = 3


def _paths(folder):
    """The newest one first."""
    return sorted(folder.glob("*.json"), reverse=True)


def _row(box):
    return [box.label, box.vessel, box.species, box.grade, box.weight, box.day, box.sale]


def write(folder, hall, seq):
    # A box is written once, with the landings, and all else names it by its place there. A label wouldn't do: it may be on
    # another box by now. In the same way an account is there once, however many numbers lead to it.
    places = {id(box): place for place, box in enumerate(hall.landings)}

    def at(boxes):
        return [places[id(box)] for box in boxes]

    accounts = {id(account): account for account in hall.accounts.values()}
    data = {
        "format": FORMAT,
        "seq": seq,
        "landings": [_row(box) for box in hall.landings],
        "clocks": {clock: {"lot": lot.name, "boxes": at(lot.boxes), "left": at(lot.left)} for clock, lot in hall.clocks.items()},
        "sales": [{"day": sale.day, "lot": sale.lot, "buyer": sale.buyer, "price": sale.price,
                   "boxes": at(sale.boxes)} for sale in hall.sales],
        "accounts": [{"numbers": account.numbers, "name": account.name, "back": account.back} for account in accounts.values()],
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
        lot = Lot(kept["lot"], [hall.landings[place] for place in kept["boxes"]])
        lot.left = [hall.landings[place] for place in kept["left"]]
        hall.clocks[clock] = lot
    for number, kept in enumerate(data["sales"], 1):
        boxes = [hall.landings[place] for place in kept["boxes"]]
        hall.sales.append(Sale(number, kept["day"], kept["lot"], kept["buyer"], kept["price"], boxes))
    for kept in data["accounts"]:
        account = Account(kept["numbers"], kept["name"], kept["back"])
        for number in account.numbers:
            hall.accounts[number] = account
    return hall
