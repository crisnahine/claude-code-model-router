"""Coupons with a limited number of uses. The database has the coupons, a counter has how many are left."""
import logging
from decimal import Decimal
from typing import Optional

from pellworth.infra import db
from pellworth.infra.caches import COUNTERS
from pellworth.infra.money import rounded
from pellworth.infra.settings import DAY

log = logging.getLogger("basket.coupons")

KEPT_FOR_CARE = 3
LONGEST_DAYS = 45


def open_campaign(code: str, uses: int, days: int) -> int:
    """Fill the counter of a new campaign, less the few coupons that customer care keeps for complaints."""
    if not 1 <= days <= LONGEST_DAYS:
        raise ValueError(f"a campaign lasts 1 to {LONGEST_DAYS} days")
    key = f"coupon:{code}"
    COUNTERS.set(key, uses, ttl=days * DAY)
    left = COUNTERS.decr(key, KEPT_FOR_CARE)
    log.info("campaign %s has %d coupons for %d days", code, left, days)
    return left


def take(code: str) -> bool:
    """Use one coupon up. False when there is none left, or when the campaign is over."""
    left = COUNTERS.decr(f"coupon:{code}")
    if left < 0:
        COUNTERS.incr(f"coupon:{code}")
        return False
    return True


def give_back(code: str) -> None:
    """For an order that was cancelled before it was paid."""
    if COUNTERS.exists(f"coupon:{code}"):
        COUNTERS.incr(f"coupon:{code}")


def discount(code: str, total: Decimal) -> Optional[Decimal]:
    """What the coupon takes off, or None when it doesn't fit the order."""
    row = db.one("SELECT percent, least_total, most_off FROM coupons WHERE code = %s", code)
    if row is None or total < row["least_total"]:
        return None
    return min(rounded(total * row["percent"] / 100), row["most_off"])
