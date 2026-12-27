"""The command line: python3 -m flies [--data FOLDER] bars|stock|show ..."""
import argparse
import sys

from flies import house, shows
from flies.errors import DataError
from flies.units import in_kilograms


def _bars(args):
    for bar in house.bars(args.data):
        use = f"house, {in_kilograms(bar.house_load)}" if bar.use == "house" else f"up to {in_kilograms(bar.limit)}"
        print(f"bar {bar.number} | {bar.position} cm | {bar.drive} | {use}")
    return 0


def _stock(args):
    found = [item for name, item in sorted(house.stock(args.data).items()) if args.text.lower() in name]
    if not found:
        raise DataError(f"nothing in stock is called {args.text}")
    for item in found:
        needs = f" | needs {' and '.join(item.needs)}" if item.needs else ""
        print(f"{item.name} | {in_kilograms(item.weight)}{needs}")
    return 0


def _show(args):
    show = shows.load(args.data, args.code)
    print(f"{show.code}, {show.title}")
    for piece in show.pieces:
        place = f"on {piece.on}" if piece.on else f"{piece.at} cm, give {piece.give} cm"
        print(f"{piece.id} | {piece.kind} | {place}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="flies", description="The books of the fly floor.")
    parser.add_argument("--data", default=".", help="the folder with house/, shows/ and seasons/ (default: this one)")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    commands.add_parser("bars", help="list the bars from the front to the back").set_defaults(run=_bars)
    stock = commands.add_parser("stock", help="list what is in stock")
    stock.add_argument("text", nargs="?", default="", help="a part of the name")
    stock.set_defaults(run=_stock)
    show = commands.add_parser("show", help="print the hang list of a show")
    show.add_argument("code")
    show.set_defaults(run=_show)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except DataError as error:
        print(f"flies: {error}", file=sys.stderr)
        return 1
