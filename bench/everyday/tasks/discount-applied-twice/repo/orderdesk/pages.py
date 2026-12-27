"""What the desk gets to read: an order, its invoice, and lists."""
from dataclasses import asdict

from . import totals
from .money import show


def as_object(shop, order):
    """The order for `show --json`."""
    sums = totals.of(shop, order)
    return {"number": order.number, "customer": order.customer, "placed": order.placed, "state": order.state, "coupon": order.coupon,
            "lines": [dict(asdict(line), sum=line.sum) for line in order.lines], **asdict(sums), "total": sums.total}


def _lines(shop, order):
    for line in order.lines:
        why = "  agreed" if line.agreed else f"  -{line.rate} %" if line.rate else ""
        yield f"{line.quantity:>5} x {shop.product(line.sku)['name']:<36}{show(line.unit):>9}{show(line.sum):>11}{why}"


def _sums(shop, order):
    sums = totals.of(shop, order)
    yield f"{'Goods':<44}{show(sums.goods):>20}"
    if sums.coupon_off:
        yield f"{'Coupon ' + order.coupon:<44}{show(-sums.coupon_off):>20}"
    yield f"{'Delivery':<44}{show(sums.delivery):>20}"
    yield f"{f'VAT {totals.VAT} %':<44}{show(sums.vat):>20}"
    yield f"{'Total':<44}{show(sums.total):>20}"


def order_page(shop, order):
    customer = shop.customer(order.customer)
    page = [f"Order {order.number}, {order.state}, placed {order.placed}", f"{customer['code']}  {customer['name']}, {customer['town']}", ""]
    page += _lines(shop, order)
    page += ["", *_sums(shop, order), ""]
    page += [f"{one['on']}  {one['what']}" for one in order.history]
    return page


def invoice(shop, order):
    customer = shop.customer(order.customer)
    return ["Brackenhollow Roasters", f"Invoice for order {order.number} of {order.placed}", "", customer["name"], customer["town"], "",
            *_lines(shop, order), "", *_sums(shop, order), "", "Please pay within 14 days. Thank you!"]


def order_line(shop, order):
    name = shop.customer(order.customer)["name"]
    return f"{order.number}  {order.placed}  {order.state:<9}  {order.customer}  {name:<30}{show(totals.of(shop, order).total):>10}"
