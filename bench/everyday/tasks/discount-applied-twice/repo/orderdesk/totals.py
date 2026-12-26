"""From the lines of an order to what the customer pays (docs/invoices.md)."""
from dataclasses import dataclass

from . import money

VAT = 8
ZONES = {"town": (450, 6000), "valley": (750, 12000), "islands": (1400, 25000)}


@dataclass(frozen=True)
class Totals:
    goods: int
    coupon_off: int
    delivery: int
    vat: int

    @property
    def total(self):
        return self.goods - self.coupon_off + self.delivery + self.vat


def coupon_off(shop, order, goods):
    if order.coupon is None:
        return 0
    coupon = shop.coupon(order.coupon)
    if goods < coupon["least"]:
        return 0
    return money.share(goods, coupon["percent"]) if "percent" in coupon else min(coupon["cents"], goods)


def of(shop, order):
    goods = sum(line.sum for line in order.lines)
    off = coupon_off(shop, order, goods)
    charge, free_from = ZONES[shop.customer(order.customer)["zone"]]
    delivery = 0 if goods - off >= free_from else charge
    return Totals(goods, off, delivery, money.share(goods - off + delivery, VAT))
