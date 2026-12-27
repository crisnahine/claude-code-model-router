"""What belongs to the house: the bars and the stock."""
import csv
import json
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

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


def out_of_service(folder) -> Dict[int, List[Tuple[str, str]]]:
    """For each bar that is or was out, the first and the last day of each time. A time without an end lasts to 9999."""
    times = {}
    for row in _rows(folder, "out-of-service.csv"):
        times.setdefault(int(row["bar"]), []).append((row["from"], row["to"] or "9999-12-31"))
    return times


def grid_limit(folder):
    """What may hang from the grid on one day, in grams."""
    return grams(json.loads((Path(folder) / "house" / "grid.json").read_text(encoding="utf-8"))["limit_kg"])


def fabrics(folder):
    """The weight of a square metre of each fabric in grams."""
    return {row["fabric"]: int(row["weight_g"]) for row in _rows(folder, "fabrics.csv")}


def stock(folder):
    """The items of the stock by their name."""
    return {
        row["item"]: Item(row["item"], int(row["weight_g"]), tuple(row["needs"].split("+")) if row["needs"] else ())
        for row in _rows(folder, "stock.csv")
    }
