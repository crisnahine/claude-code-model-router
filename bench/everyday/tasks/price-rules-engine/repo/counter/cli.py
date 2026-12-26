"""python3 -m counter: quote, invoice, pick, reorder and find."""
import argparse
import json
import sys

from counter import catalog, invoices, orders, picking, quoting, stock
from counter.errors import CounterError
from counter.money import pounds


def parser():
    top = argparse.ArgumentParser(prog="counter", description="The order desk of Marlspit Trade Supply.")
    commands = top.add_subparsers(dest="command", required=True)
    one = commands.add_parser("quote", help="price an order and print the quote as JSON")
    one.add_argument("order")
    one = commands.add_parser("invoice", help="price an order and print an invoice")
    one.add_argument("order")
    one.add_argument("number")
    one = commands.add_parser("pick", help="print the picking list of an order")
    one.add_argument("order")
    commands.add_parser("reorder", help="list what has to be bought")
    one = commands.add_parser("find", help="search the catalogue")
    one.add_argument("words", nargs="+")
    return top


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "quote":
            print(json.dumps(quoting.quote(orders.read_order(args.order)), indent=2))
        elif args.command == "invoice":
            sys.stdout.write(invoices.render(quoting.quote(orders.read_order(args.order)), args.number))
        elif args.command == "pick":
            sys.stdout.write(picking.render(orders.read_order(args.order)["lines"], picking.read_bins()))
        elif args.command == "reorder":
            for sku, quantity in stock.reorder(stock.read_stock()):
                print(f"{sku}  {quantity:,}")
        else:
            for product in catalog.search(" ".join(args.words)):
                per = "" if product.per == 1 else f" per {product.per}"
                print(f"{product.sku}  {product.description}, {pounds(product.price)}{per}")
    except CounterError as error:
        print(f"counter: {error}", file=sys.stderr)
        return 1
    return 0
