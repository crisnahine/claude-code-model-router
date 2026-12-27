"""Discount codes and the discounts that a booking gets by itself."""
import datetime as dt
from dataclasses import dataclass
from typing import List, Optional, Tuple

from flagkit import flags

from services.common import flag_keys
from services.common.context import RequestContext

MOST_PERCENT = 40


@dataclass(frozen=True)
class Discount:
    code: str
    percent: int
    starts: dt.date
    ends: dt.date
    route: Optional[str] = None
    early_days: int = 0

    def fits(self, route: str, sails: dt.date, today: dt.date) -> bool:
        return (self.starts <= today <= self.ends and self.route in (None, route)
                and (sails - today).days >= self.early_days)


def best(discounts: List[Discount]) -> List[Discount]:
    return [max(discounts, key=lambda d: (d.percent, d.code))] if discounts else []


def apply(ctx: RequestContext, total_pence: int, discounts: List[Discount], route: str, sails: dt.date,
          today: dt.date) -> Tuple[int, List[str]]:
    """The price after discounts and the codes that were used. Stacked discounts come off one after the other, largest
    first, and never take more than MOST_PERCENT together."""
    fitting = [d for d in discounts if d.fits(route, sails, today)]
    if not flags.is_on(flag_keys.DISCOUNT_STACKING, fallback=True, **ctx.flag_args()):
        fitting = best(fitting)
    price, used = total_pence, []
    for discount in sorted(fitting, key=lambda d: (-d.percent, d.code)):
        price -= price * discount.percent // 100
        used.append(discount.code)
    floor = total_pence - total_pence * MOST_PERCENT // 100
    return max(price, floor), used
