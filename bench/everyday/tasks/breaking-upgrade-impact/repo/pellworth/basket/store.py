"""Baskets live in the cache alone until somebody checks out."""
import uuid
from typing import Dict, List, Optional

from pellworth.infra.caches import BASKETS
from pellworth.infra.settings import ACCOUNT_BASKET_TTL, BASKET_TTL, SAVED_FOR_LATER_TTL

MOST_OF_ONE = 99


def new_id() -> str:
    return uuid.uuid4().hex


def basket_key(basket_id: str) -> str:
    return f"b:{basket_id}"


def load(basket_id: str) -> Dict[str, int]:
    """Quantity by article number. A basket that is gone is an empty one."""
    return BASKETS.get(basket_key(basket_id), {})


def save(basket_id: str, lines: Dict[str, int], customer_id: Optional[int] = None) -> None:
    """A guest's basket is kept for a month, that of a customer for half a year."""
    lines = {sku: min(quantity, MOST_OF_ONE) for sku, quantity in lines.items() if quantity > 0}
    if customer_id is None:
        BASKETS.set(basket_key(basket_id), lines, ttl=BASKET_TTL)
    else:
        BASKETS.set(basket_key(f"customer:{customer_id}"), lines, ttl=ACCOUNT_BASKET_TTL)


def add(basket_id: str, sku: str, quantity: int = 1) -> Dict[str, int]:
    lines = load(basket_id)
    lines[sku] = min(lines.get(sku, 0) + quantity, MOST_OF_ONE)
    save(basket_id, lines)
    return lines


def seen(basket_id: str) -> bool:
    """Somebody opened the basket: its month starts again."""
    return BASKETS.touch(basket_key(basket_id), BASKET_TTL)


def save_for_later(basket_id: str, skus: List[str]) -> None:
    key = f"later:{basket_id}"
    kept = BASKETS.get(key, [])
    BASKETS.set(key, kept + [sku for sku in skus if sku not in kept], ttl=SAVED_FOR_LATER_TTL)


def merge(basket_id: str, customer_id: int) -> Dict[str, int]:
    """At sign-in the guest's basket goes into that of the account. The larger quantity counts, so that signing in
    twice doesn't buy everything twice."""
    account = f"customer:{customer_id}"
    with BASKETS.lock(f"merge:{customer_id}", timeout=5):
        lines = load(account)
        for sku, quantity in load(basket_id).items():
            lines[sku] = max(quantity, lines.get(sku, 0))
        save(account, lines, customer_id)
        BASKETS.delete(basket_key(basket_id))
    return lines
