"""Products one by one and in small sets, by article number or by the id in our database."""
import logging
from typing import Any, Dict, List, Optional

from pellworth.catalog.models import Product
from pellworth.infra import db
from pellworth.infra.cache_helpers import drop
from pellworth.infra.caches import CATALOG
from pellworth.infra.settings import HOUR

log = logging.getLogger("catalog.products")

FIELDS = "id, sku, name, category, price, unit, vat_percent, allergens, chilled"


def load(sku: str) -> Optional[Dict[str, Any]]:
    """One product as a dict, or None when we don't sell it."""
    known = CATALOG.get(f"product:{sku}")
    if known is not None:
        return known
    row = db.one(f"SELECT {FIELDS} FROM products WHERE sku = %s AND NOT retired", sku)
    if row is None:
        return None
    product = Product.from_row(row)
    CATALOG.set(f"product:{sku}", product.as_dict(), ttl=HOUR)
    return product.as_dict()


def names(skus: List[str]) -> Dict[str, str]:
    """The names of some products. Whatever the cache doesn't know is fetched in one query."""
    keys = {f"name:{sku}": sku for sku in skus}
    known = CATALOG.get_many(keys)
    unknown = [sku for key, sku in keys.items() if known[key] is None]
    fresh = {}
    if unknown:
        rows = db.query("SELECT sku, name FROM products WHERE sku = ANY(%s)", unknown)
        fresh = {row["sku"]: row["name"] for row in rows}
        CATALOG.set_many({f"name:{sku}": name for sku, name in fresh.items()}, ttl=6 * HOUR)
    return {sku: known[key] or fresh.get(sku, sku) for key, sku in keys.items()}


def sku_of(product_id: int) -> Optional[str]:
    """The article number behind an id in an old link."""
    sku = CATALOG.get(product_id)
    if sku is None:
        row = db.one("SELECT sku FROM products WHERE id = %s", product_id)
        if row is None:
            log.info("old link to product %d, which never was", product_id)
            return None
        sku = row["sku"]
        CATALOG.set(str(product_id), sku)
    return sku


def changed(skus: List[str]) -> int:
    """Called by the back office after an edit. The next visitor gets the product from the database."""
    dropped = drop(CATALOG, [f"product:{sku}" for sku in skus])
    dropped += drop(CATALOG, [f"name:{sku}" for sku in skus])
    log.info("%d products changed, %d entries dropped", len(skus), dropped)
    return dropped
