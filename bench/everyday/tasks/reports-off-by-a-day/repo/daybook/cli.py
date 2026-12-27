"""The commands of `python3 -m daybook` (docs/reports.md)."""
import argparse
import json
import sys
from pathlib import Path

from . import check, clock, daily, due, export, month, week
from .errors import DaybookError


def parser() -> argparse.ArgumentParser:
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--data", type=Path, default=Path("data"), help="the data folder (default: data)")
    shared.add_argument("--json", action="store_true", help="print JSON")
    main_parser = argparse.ArgumentParser(prog="daybook", description="Sales reports by trading day.")
    commands = main_parser.add_subparsers(dest="command", required=True)

    def add(name, about, *arguments):
        one = commands.add_parser(name, help=about, parents=[shared])
        for argument in arguments:
            one.add_argument(argument, required=True) if argument.startswith("--") else one.add_argument(argument)

    add("daily", "one trading day of a branch", "branch", "date")
    add("week", "seven trading days", "branch", "date")
    add("month", "a calendar month, added up", "branch", "month")
    add("export", "a row for each order", "branch", "first", "last")
    add("due", "the last trading day that has ended, for each branch", "--at")
    add("check", "look for lines that don't fit the format")
    return main_parser


def run(args):
    """The report that the arguments ask for, and the function that writes it for people."""
    data = args.data
    if args.command == "daily":
        return daily.report(data, args.branch, clock.parse_date(args.date)), daily.show
    if args.command == "week":
        return week.report(data, args.branch, clock.parse_date(args.date)), week.show
    if args.command == "month":
        return month.report(data, args.branch, args.month), month.show
    if args.command == "export":
        first, last = clock.parse_date(args.first), clock.parse_date(args.last)
        return export.report(data, args.branch, first, last), export.show
    if args.command == "due":
        return due.report(data, clock.parse_moment(args.at)), due.show
    return check.problems(data), lambda _, found: "\n".join(found) or "All fits."


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        made, show = run(args)
        print(json.dumps(made, indent=2, ensure_ascii=False) if args.json else show(args.data, made))
    except DaybookError as error:
        print(f"daybook: {error}", file=sys.stderr)
        return 2
    return 0
