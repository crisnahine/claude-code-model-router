"""What belongs to the house: the bars and the stock."""
import csv
from pathlib import Path
from typing import NamedTuple, Optional, Tuple

from flies.units import grams


class Bar(NamedTuple):
    number: int
    position: int
    drive: str
    limit: int
    cradle: Optional[int]
    use: str
    house_load: int
    house_depth: int


class Item(NamedTuple):
    name: str
    weight: int
    needs: Tuple[str, ...]


def _rows(folder, name):
    with open(Path(folder) / "house" / name, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def bars(folder):
    """All bars, from the front of the stage to the back."""
    found = [
        Bar(
            int(row["bar"]),
            int(row["position_cm"]),
            row["drive"],
            grams(row["limit_kg"]),
            int(row["cradle"]) if row["cradle"] else None,
            row["use"],
            grams(row["house_load_kg"] or 0),
            int(row["house_depth_cm"] or 0),
        )
        for row in _rows(folder, "bars.csv")
    ]
    return sorted(found, key=lambda bar: bar.position)


def stock(folder):
    """The items of the stock by their name."""
    return {
        row["item"]: Item(row["item"], int(row["weight_g"]), tuple(row["needs"].split("+")) if row["needs"] else ())
        for row in _rows(folder, "stock.csv")
    }
