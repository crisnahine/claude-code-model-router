"""The commands of `python3 -m orderdesk` (docs/commands.md)."""
import argparse
import json
import sys
from pathlib import Path

from . import changes, days, entry, money, pages, reports
from .errors import DeskError
from .shop import Shop


def pair(text):
    """(sku, pieces) of HARB-1000=6."""
    sku, sign, number = text.partition("=")
    if not sku or not sign or not (number.isascii() and number.isdigit()):
        raise DeskError(f"{text!r} is not like HARB-1000=6")
    return sku, int(number)


def price(text):
    """(sku, cents) of HARB-1000=24.50."""
    sku, sign, amount = text.partition("=")
    if not sku or not sign:
        raise DeskError(f"{text!r} is not like HARB-1000=24.50")
    return sku, money.parse(amount)


def place(shop, args):
    coupon = args.coupon or None
    return entry.place(shop, args.customer, [pair(text) for text in args.wanted], args.on, dict(map(price, args.price)), coupon)


def add(shop, args):
    sku, quantity = pair(args.wanted)
    return changes.add(shop, args.order, sku, quantity, args.on, money.parse(args.price) if args.price else None)


def change(shop, args):
    return changes.set_quantity(shop, args.order, *pair(args.wanted), args.on)


# Command -> what it does to the shop. Each gives back the order that it entered or changed.
WRITING = {
    "place": place,
    "repeat": lambda shop, args: entry.repeat(shop, args.order, args.on),
    "add": add,
    "change": change,
    "remove": lambda shop, args: changes.remove(shop, args.order, args.sku, args.on),
    "move": lambda shop, args: changes.move(shop, args.order, args.customer, args.on),
    "coupon": lambda shop, args: changes.set_coupon(shop, args.order, args.code, args.on),
    "send": lambda shop, args: changes.close(shop, args.order, "sent", args.on),
    "cancel": lambda shop, args: changes.close(shop, args.order, "cancelled", args.on),
}


def show(shop, args):
    order = shop.order(args.order)
    return [json.dumps(pages.as_object(shop, order), indent=2)] if args.json else pages.order_page(shop, order)


def orders(shop, args):
    code = shop.customer(args.customer)["code"] if args.customer else None
    return [pages.order_line(shop, order) for order in shop.orders
            if (code is None or order.customer == code) and (not args.open or order.state == "open")]


def month(shop, args):
    return [f"{code}  {shop.customer(code)['name']:<30}{count:>4}{money.show(cents):>12}"
            for code, count, cents in reports.month(shop, days.parse_month(args.month))]


READING = {
    "show": show,
    "invoice": lambda shop, args: pages.invoice(shop, shop.order(args.order)),
    "orders": orders,
    "roast": lambda shop, args: [f"{name:<28}{grams / 1000:>9.2f} kg" for name, grams in reports.roast(shop)],
    "month": month,
}


def parser():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--data", type=Path, default=Path("data"), help="the data folder (default: data)")
    top = argparse.ArgumentParser(prog="orderdesk", description="The order desk of Brackenhollow Roasters.")
    commands = top.add_subparsers(dest="command", required=True)
    one = {name: commands.add_parser(name, parents=[shared]) for name in [*WRITING, *READING]}
    for name in WRITING:
        one[name].add_argument("--on", required=True, help="the day of the command")
    for name in ("repeat", "add", "change", "remove", "move", "coupon", "send", "cancel", "show", "invoice"):
        one[name].add_argument("order", type=int)
    one["place"].add_argument("customer")
    one["place"].add_argument("wanted", nargs="+", metavar="SKU=PIECES")
    one["place"].add_argument("--price", action="append", default=[], metavar="SKU=AMOUNT")
    one["place"].add_argument("--coupon")
    one["add"].add_argument("wanted", metavar="SKU=PIECES")
    one["add"].add_argument("--price", metavar="AMOUNT")
    one["change"].add_argument("wanted", metavar="SKU=PIECES")
    one["remove"].add_argument("sku")
    one["move"].add_argument("customer")
    one["coupon"].add_argument("code")
    one["show"].add_argument("--json", action="store_true")
    one["orders"].add_argument("--customer")
    one["orders"].add_argument("--open", action="store_true")
    one["month"].add_argument("month")
    return top


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        shop = Shop(args.data)
        if args.command in WRITING:
            args.on = days.parse(args.on)
            order = WRITING[args.command](shop, args)
            shop.save()
            lines = pages.order_page(shop, order)
        else:
            lines = READING[args.command](shop, args)
        for line in lines:
            print(line)
    except DeskError as error:
        print(f"orderdesk: {error}", file=sys.stderr)
        return 2
    return 0
