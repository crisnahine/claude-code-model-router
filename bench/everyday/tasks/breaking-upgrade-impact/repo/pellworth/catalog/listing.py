"""Category pages: the tiles, the filters beside them and the range of the price slider."""
from collections import Counter
from decimal import Decimal
from typing import Dict, List, Tuple

from quillcache import cached

from pellworth.catalog.models import Product
from pellworth.infra import db
from pellworth.infra.caches import CATALOG
from pellworth.infra.settings import MINUTE

PER_PAGE = 48


def products_in(category: str) -> List[Product]:
    rows = db.query("SELECT * FROM products WHERE category = %s AND NOT retired ORDER BY rank, sku", category)
    return [Product.from_row(row) for row in rows]


@cached(CATALOG, seconds=10 * MINUTE)
def page(category: str, number: int = 1) -> List[Dict[str, str]]:
    """The tiles of one page, the first being page 1."""
    start = (number - 1) * PER_PAGE
    return [product.as_tile() for product in products_in(category)[start:start + PER_PAGE]]


@cached(CATALOG, 5 * MINUTE)
def facets(category: str) -> Dict[str, int]:
    """How many products each filter would leave."""
    found = Counter()
    for product in products_in(category):
        found["chilled"] += product.chilled
        for allergen in product.allergens:
            found[f"without {allergen}"] -= 1
    total = len(products_in(category))
    return {name: total + n if name.startswith("without ") else n for name, n in sorted(found.items())}


@cached(CATALOG, 30 * MINUTE)
def price_range(category: str) -> Tuple[int, int]:
    """The two ends of the price slider in whole pounds. An empty category has a slider from 0 to 0."""
    prices = [product.price for product in products_in(category)] or [Decimal("0")]
    return int(min(prices)), int(max(prices)) + (max(prices) % 1 > 0)


def breadcrumbs(category: str) -> List[str]:
    """`fresh/fruit/apples` gives the three links above the page."""
    parts = category.split("/")
    return ["/".join(parts[:n]) for n in range(1, len(parts) + 1)]
