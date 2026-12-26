"""The tables of docs/pricing/policy-2027.md with docs/pricing/corrections.md, and the contract prices.

Percentages are tenths of a percent, so that 22.5% is 225."""
import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

PATH = Path(__file__).resolve().parent.parent / "data" / "contract_prices.csv"

BREAKS = {"AB": (1, 10, 50), "AD": (1, 12, 48), "FX": (1, 500, 5000), "TM": (1, 50, 200), "SH": (1, 5, 20),
          "HT": (1, 5, 20), "FN": (1, 4, 24), "WW": (1, 10, 25)}
TRADE = {
    "AB": {"Bronze": 50, "Silver": 100, "Gold": 150},
    "AD": {"Bronze": 40, "Silver": 80, "Gold": 120},
    "FX": {"Bronze": 100, "Silver": 150, "Gold": 225},
    "TM": {"Bronze": 0, "Silver": 25, "Gold": 75},
    "SH": {"Bronze": 25, "Silver": 50, "Gold": 75},
    "HT": {"Bronze": 50, "Silver": 100, "Gold": 125},
    "FN": {"Bronze": 50, "Silver": 75, "Gold": 125},
    "WW": {"Bronze": 0, "Silver": 50, "Gold": 100},
}
LAST_COLUMN_LESS = 50


@dataclass(frozen=True)
class Promotion:
    code: str
    families: tuple
    products: tuple
    off: int
    first: str
    last: str
    most: Optional[int]

    def covers(self, product):
        return product.sku in self.products or (product.family in self.families and not product.net)


PROMOTIONS = {p.code: p for p in (
    Promotion("NEWYEAR27", ("AB", "AD", "FX", "HT", "FN", "WW"), (), 120, "2027-01-02", "2027-01-31", 6000),
    Promotion("GRIT15", ("AB",), (), 150, "2027-02-01", "2027-03-21", 4000),
    Promotion("FIXFEST", ("FX", "AD"), (), 200, "2027-04-19", "2027-05-02", 7500),
    Promotion("SHARPEN", (), ("AB-170", "HT-610", "HT-611", "HT-612", "HT-613", "HT-660"), 175, "2027-05-10",
              "2027-05-31", None),
    Promotion("DECKDAYS", ("TM", "FN"), (), 100, "2027-06-01", "2027-07-31", 12000),
    Promotion("SAFE27", ("WW",), (), 150, "2027-09-06", "2027-09-30", 5000),
    Promotion("WINTERFIT", ("AD", "SH", "FN"), (), 75, "2027-11-01", "2027-12-12", 9000),
)}
FLOORS = {"AB-122": 1450, "AB-140": 2040, "AD-203": 2240, "AD-231": 2795, "FX-306": 690, "FX-321": 2525, "SH-504": 6200,
          "TM-421": 392, "HT-613": 3590, "HT-621": 6745, "FN-711": 7650, "FN-760": 3870, "WW-810": 5575, "WW-870": 1960}
REBATES = ((400000, 35), (150000, 20), (50000, 10))
REBATE_MOST = 20000
SMALL_ORDER_BELOW, SMALL_ORDER_CHARGE = 3000, 495
VAT_PERCENT = 20


def promotion(code, date):
    """The promotion with this code if it runs on the date, or None."""
    found = PROMOTIONS.get((code or "").upper())
    return found if found and found.first <= date <= found.last else None


@lru_cache(maxsize=None)
def contracts():
    found = {}
    with open(PATH, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            found.setdefault((row["customer"], row["sku"]), []).append(
                (int(row["price"]), int(row["from_quantity"]), row["first"], row["last"]))
    return found


def contract_price(account, sku, quantity, date):
    for price, start, first, last in contracts().get((account, sku), ()):
        if quantity >= start and first <= date <= last:
            return price
    return None
