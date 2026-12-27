"""Delivery zones and charges for 2027 (docs/pricing/delivery.md)."""
import csv
import re
from functools import lru_cache
from pathlib import Path

from counter.errors import OrderError

PATH = Path(__file__).resolve().parent.parent / "data" / "delivery_zones.csv"
# Up to 5, 25 and 100 kg, then each further 50 kg or part of it
STEPS = (5_000, 25_000, 100_000)
FURTHER = 50_000
CHARGES = {"A": (450, 795, 1800, 600), "B": (650, 1150, 2750, 950), "C": (1100, 1975, 4900, 1725),
           "D": (1850, 3600, 8800, 3100)}
FREE_FROM = {"A": 20000, "B": 35000}
LONG_GOODS = {"A": 1400, "B": 1400, "C": 2250, "D": 2250}


@lru_cache(maxsize=None)
def zones():
    """Areas and the districts that have a zone of their own."""
    with open(PATH, encoding="utf-8", newline="") as fh:
        return {row["place"]: row["zone"] for row in csv.DictReader(fh)}


def zone(postcode):
    district = (postcode or "").split(" ")[0]
    area = re.match(r"[A-Z]*", district).group()
    if area not in zones():
        raise OrderError(f"we don't deliver to {postcode!r}")
    return zones().get(district) or zones()[area]


def by_weight(where, hundredths):
    """The charge for a weight in hundredths of a gram, so that part of a hundred fixings stays exact."""
    for step, charge in zip(STEPS, CHARGES[where]):
        if hundredths <= step * 100:
            return charge
    over = hundredths - STEPS[-1] * 100
    return CHARGES[where][2] + -(-over // (FURTHER * 100)) * CHARGES[where][3]


def charge(where, goods, hundredths, long_goods):
    """What delivery to a zone costs, before VAT."""
    free = where in FREE_FROM and goods >= FREE_FROM[where]
    return (0 if free else by_weight(where, hundredths)) + (LONG_GOODS[where] if long_goods else 0)
