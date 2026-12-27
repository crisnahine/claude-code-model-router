"""The commands. docs/commands.md lists them."""
import argparse
import datetime
import sys
from pathlib import Path

from quotabook import report, store
from quotabook.errors import Refused


def main(argv, today=None):
    parser = argparse.ArgumentParser(prog="quotabook")
    parser.add_argument("--data", type=Path, default=Path("data"))
    commands = parser.add_subparsers(dest="command", required=True)
    left = commands.add_parser("left")
    land = commands.add_parser("land")
    land.add_argument("day", type=datetime.date.fromisoformat)
    for command in (left, land):
        command.add_argument("vessel")
        command.add_argument("stock")
    land.add_argument("kg", type=int)
    land.add_argument("form", nargs="?", default="whole")
    commands.add_parser("report")
    args = parser.parse_args(argv)
    year = args.day.year if args.command == "land" else (today or datetime.date.today()).year
    book = store.load(args.data, year)
    if args.command == "report":
        print("\n".join(report.lines(store.quotas(args.data, year), book)))
        return 0
    if args.command == "land":
        try:
            book.land(args.day, args.vessel, args.stock, args.kg, args.form)
        except (Refused, ValueError) as error:
            print(f"not entered: {error}", file=sys.stderr)
            return 1
        store.add(args.data, year, do="land", day=args.day.isoformat(), vessel=args.vessel, stock=args.stock, kg=args.kg, form=args.form)
    print(f"{book.left(args.vessel, args.stock)} kg of {args.stock} left")
    return 0
