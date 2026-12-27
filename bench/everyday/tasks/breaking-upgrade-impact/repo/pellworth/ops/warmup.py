"""Fills the caches before the shop opens, so that the first visitors don't wait."""
import datetime as dt
import logging
from typing import Dict, List

from pellworth.catalog import listing
from pellworth.catalog.models import Product
from pellworth.delivery import slots
from pellworth.infra import db
from pellworth.infra.cache_helpers import in_parts, once
from pellworth.infra.caches import CATALOG
from pellworth.infra.settings import HOUR, MINUTE
from pellworth.orders import quotes

log = logging.getLogger("ops.warmup")

PAGES = 3


def home_page(products: List[Product]) -> Dict[str, List[Dict[str, str]]]:
    """A row of tiles for each category on the first page."""
    rows: Dict[str, List[Dict[str, str]]] = {}
    for product in products:
        rows.setdefault(product.category.split("/")[0], []).append(product.as_tile())
    return {name: tiles[:6] for name, tiles in sorted(rows.items())}


def warm(days: List[dt.date], areas: List[str]) -> int:
    """Gives the number of products that were touched, or 0 when another server is at it."""
    if not once(CATALOG, "warm-up", 20 * MINUTE):
        return 0
    products = [Product.from_row(row) for row in db.query("SELECT * FROM products WHERE NOT retired ORDER BY rank LIMIT 2000")]
    for part in in_parts(products, 500):
        CATALOG.set_many({f"name:{product.sku}": product.name for product in part}, ttl=6 * HOUR)
    CATALOG.set("home", home_page(products), ttl=HOUR)
    for category in sorted({product.category for product in products}):
        for number in range(1, PAGES + 1):
            listing.page(category, number)
    quotes.fill([product.sku for product in products[:300]])
    for day in days:
        if slots.needs_warming(day):
            for area in areas:
                slots.free_hours(day, area)
    log.info("%d products, %d days", len(products), len(days))
    return len(products)
