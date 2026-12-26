"""The catalogue: what we sell, from data/catalog/, one CSV file per product family.

Columns: sku, description, unit, per (how many units the price and the weight are for), price (pence), grams, vat
(S standard, Z zero)."""
import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from counter.errors import OrderError

FOLDER = Path(__file__).resolve().parent.parent / "data" / "catalog"


@dataclass(frozen=True)
class Product:
    sku: str
    description: str
    unit: str
    per: int
    price: int
    grams: int
    zero_rated: bool

    @property
    def family(self):
        return self.sku.split("-")[0]


def read_file(path):
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            yield Product(sku=row["sku"], description=row["description"], unit=row["unit"], per=int(row["per"]),
                          price=int(row["price"]), grams=int(row["grams"]), zero_rated=row["vat"] == "Z")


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
