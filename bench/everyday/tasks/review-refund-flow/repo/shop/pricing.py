"""What an order costs: discount codes and shipping."""
import dataclasses

from shop import config, money
from shop.errors import BadRequest

SHIPPING = {"EUR": {"standard": 495, "express": 1290}, "GBP": {"standard": 425, "express": 1150}}


@dataclasses.dataclass(frozen=True)
class Discount:
    """A code that takes a percentage, or a fixed amount, off the goods of an order."""

    code: str
    percent: int = 0
    amount: int = 0

    def of(self, goods):
        return min(goods, self.amount + money.share(goods, self.percent, 100))


def lines_after(discount, prices):
    """What each line comes to when the discount is spread over them. `prices` are the lines' totals."""
    if discount is None:
        return list(prices)
    off = money.spread(discount.of(sum(prices)), prices)
    return [price - part for price, part in zip(prices, off)]


def shipping(goods, currency, service):
    """The shipping charge. Standard shipping is free from a certain value of goods on, after discounts."""
    try:
        charge = SHIPPING[currency][service]
    except KeyError:
        raise BadRequest(f"no {service} shipping in {currency}") from None
    if service == "standard" and goods >= config.FREE_SHIPPING_FROM[currency]:
        return 0
    return charge
