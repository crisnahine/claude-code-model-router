"""The catalogue: what we sell, from data/catalog/, one CSV file per product family.

Columns: sku, description, unit, per (how many units the prices and the weight are for), price_1 to price_3 (pence, for the
three quantity columns of the family, empty where the list has a dash), grams, marks (N net, L long goods, Z zero-rated)."""
import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional, Tuple

from counter.errors import OrderError

FOLDER = Path(__file__).resolve().parent.parent / "data" / "catalog"


@dataclass(frozen=True)
class Product:
    sku: str
    description: str
    unit: str
    per: int
    prices: Tuple[Optional[int], ...]
    grams: int
    marks: str

    @property
    def family(self):
        return self.sku.split("-")[0]

    @property
    def price(self):
        """The price for the smallest quantity."""
        return self.prices[0]

    @property
    def net(self):
        return "N" in self.marks

    @property
    def long(self):
        return "L" in self.marks

    @property
    def zero_rated(self):
        return "Z" in self.marks


def read_file(path):
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            prices = tuple(int(row[f"price_{n}"]) if row[f"price_{n}"] else None for n in (1, 2, 3))
            yield Product(sku=row["sku"], description=row["description"], unit=row["unit"], per=int(row["per"]),
                          prices=prices, grams=int(row["grams"]), marks=row["marks"])


@lru_cache(maxsize=None)
def products():
    """Every product by its sku."""
    found = {}
    for path in sorted(FOLDER.glob("*.csv")):
        for product in read_file(path):
            if product.sku in found:
                raise ValueError(f"{path.name}: {product.sku} is in the catalogue twice")
            found[product.sku] = product
    return found


def product(sku):
    try:
        return products()[sku]
    except (KeyError, TypeError):
        raise OrderError(f"we don't sell {sku!r}") from None


def search(words):
    """Products whose description has every one of the words, by sku."""
    wanted = words.lower().split()
    return [p for sku, p in sorted(products().items()) if all(w in p.description.lower() for w in wanted)]
