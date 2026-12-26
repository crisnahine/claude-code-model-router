"""The commands of `python3 -m packroom`."""
import argparse
import json
import sys
from datetime import date, datetime

from packroom import carriers, manifest, money, orders, pickups, quotes, tracking


def show_carriers(args):
    for code, carrier in sorted(carriers.CARRIERS.items()):
        until = carrier.valid_until.isoformat() if carrier.valid_until else "open"
        print(f"{code:<12}{carrier.name:<20}{carrier.valid_from} to {until:<12}{' '.join(sorted(carrier.countries))}")


def show_offers(args):
    for order in orders.read(args.file):
        found = quotes.offers(order.shipment)
        if not found:
            why = ", ".join(f"{code}: {reason}" for code, reason in quotes.refusals(order.shipment).items())
            print(f"{order.number:<12}nobody takes it ({why})")
        for quote in found if args.all else found[:1]:
            print(f"{order.number:<12}{quote.carrier:<12}{money.euros(quote.total_cents):>9}")


def show_quote(args):
    for order in orders.read(args.file):
        try:
            print(json.dumps({"order": order.number, **quotes.quote(args.carrier, order.shipment).as_dict()}))
        except quotes.Refused as refused:
            print(json.dumps({"order": order.number, "carrier": args.carrier, "refused": refused.reason}))


def show_track(args):
    code, link = tracking.find(args.number)
    print(f"{carriers.get(code).name}: {link}")


def show_pickup(args):
    print(f"{pickups.next_pickup(args.carrier, args.packed):%a %Y-%m-%d %H:%M}")


def show_manifest(args):
    todo = orders.read(args.file)
    for day in sorted({order.shipment.ship_date for order in todo} if args.day is None else {args.day}):
        print(manifest.manifest(args.carrier, todo, day))


def parser():
    top = argparse.ArgumentParser(prog="packroom")
    commands = top.add_subparsers(dest="command", required=True)
    commands.add_parser("carriers").set_defaults(run=show_carriers)
    one = commands.add_parser("offers")
    one.add_argument("file")
    one.add_argument("--all", action="store_true", help="every carrier that takes it, not the cheapest alone")
    one.set_defaults(run=show_offers)
    one = commands.add_parser("quote")
    one.add_argument("carrier")
    one.add_argument("file")
    one.set_defaults(run=show_quote)
    one = commands.add_parser("track")
    one.add_argument("number")
    one.set_defaults(run=show_track)
    one = commands.add_parser("pickup")
    one.add_argument("carrier")
    one.add_argument("packed", type=datetime.fromisoformat, help="such as 2026-11-20T16:10")
    one.set_defaults(run=show_pickup)
    one = commands.add_parser("manifest")
    one.add_argument("carrier")
    one.add_argument("file")
    one.add_argument("--day", type=date.fromisoformat)
    one.set_defaults(run=show_manifest)
    return top


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        args.run(args)
    except LookupError as error:
        print(error.args[0], file=sys.stderr)
        return 1
    return 0
