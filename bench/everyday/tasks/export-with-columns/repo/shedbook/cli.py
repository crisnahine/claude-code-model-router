"""The command line: python3 -m shedbook COMMAND. Each command is a module in commands/ with add(), which describes it
to argparse, and run(), which does the work."""
import argparse
import datetime
import sys

from shedbook import __version__, dates
from shedbook.commands import back, export, items, late, lend, members, report, stats
from shedbook.errors import ShedbookError
from shedbook.store import Store

COMMANDS = (back, export, items, late, lend, members, report, stats)


def build_parser():
    parser = argparse.ArgumentParser(prog="shedbook", description="The books of the Tarnbrook Tool Library.")
    parser.add_argument("--data", metavar="DIR", default="data", help="the folder with the books (default: data)")
    parser.add_argument("--today", metavar="DATE", help="the day to count from (default: the day it is)")
    parser.add_argument("--version", action="version", version=f"shedbook {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)
    for command in COMMANDS:
        command.add(commands).set_defaults(run=command.run)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        today = dates.from_option(args.today, "--today") if args.today else datetime.date.today()
        args.run(args, Store(args.data), today)
    except ShedbookError as error:
        print(f"shedbook {args.command}: {error}", file=sys.stderr)
        return error.exit_code
    return 0
