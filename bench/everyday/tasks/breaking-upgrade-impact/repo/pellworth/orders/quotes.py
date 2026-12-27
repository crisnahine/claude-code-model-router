"""Prices for baskets. Working one out takes four queries, and a basket has thirty lines."""
from decimal import Decimal
from typing import Dict, List

from pellworth.infra import db
from pellworth.infra.cache_helpers import remember
from pellworth.infra.caches import PRICES
from pellworth.infra.money import rounded
from pellworth.infra.settings import MINUTE
from pellworth.orders.models import Quote


def quote_key(sku: str, group: str) -> str:
    return f"q:{group}:{sku}"


def work_out(sku: str, group: str) -> Quote:
    row = db.one("SELECT price FROM products WHERE sku = %s", sku)
    offer = db.one("SELECT name, percent FROM offers WHERE sku = %s AND customer_group = %s AND now() < ends", sku, group)
    if offer is None:
        return Quote(sku, row["price"])
    return Quote(sku, rounded(row["price"] * (100 - offer["percent"]) / 100), offer["name"], row["price"])


def quote(sku: str, group: str = "all") -> Quote:
    return remember(PRICES, quote_key(sku, group), lambda: work_out(sku, group), ttl=15 * MINUTE)


def basket_total(lines: Dict[str, int], group: str = "all") -> Decimal:
    return sum((quote(sku, group).price * quantity for sku, quantity in lines.items()), Decimal("0"))


def fill(skus: List[str], group: str = "all") -> int:
    """Work out the quotes that aren't there, before the evening rush. Gives how many that were."""
    keys = {quote_key(sku, group): sku for sku in skus}
    there = PRICES.get_many(list(keys))
    added = 0
    for key, known in there.items():
        if known is None:
            PRICES.set(key, work_out(keys[key], group))
            added += 1
    return added


def offers_changed(skus: List[str], groups: List[str]) -> int:
    """New offers count from now on, not from when the old quotes run out."""
    if not skus or not groups:
        return 0
    return PRICES.delete(*(quote_key(sku, group) for sku in skus for group in groups))
