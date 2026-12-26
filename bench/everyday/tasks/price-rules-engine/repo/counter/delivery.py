"""Delivery zones and charges, as docs/pricing-2026/policy.md gives them."""
import csv
import re
from functools import lru_cache
from pathlib import Path

from counter.errors import OrderError

PATH = Path(__file__).resolve().parent.parent / "data" / "delivery_zones.csv"
CHARGES = {"A": 595, "B": 895, "C": 1650, "D": 2900}
FREE_FROM = 15000
FREE_ZONES = ("A", "B")


@lru_cache(maxsize=None)
def areas():
    with open(PATH, encoding="utf-8", newline="") as fh:
        return {row["area"]: row["zone"] for row in csv.DictReader(fh)}


def zone(postcode):
    match = re.match(r"[A-Z]+", postcode or "")
    area = match.group() if match else ""
    if area not in areas():
        raise OrderError(f"we don't deliver to {postcode!r}")
    return areas()[area]


def charge(delivery, goods):
    """What delivery costs for an order with this goods total, before VAT."""
    if delivery["method"] == "collect":
        return 0
    where = zone(delivery.get("postcode"))
    if where in FREE_ZONES and goods >= FREE_FROM:
        return 0
    return CHARGES[where]
