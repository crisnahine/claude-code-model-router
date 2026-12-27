"""The commands of the office. docs/commands.md lists them."""
import argparse
import datetime
import sys

from fishhall import dayreport, invoices, office, statements, weeks


def _status(books):
    return [f"Events in the journal: {books.events}", f"Started from: {books.start}", f"Read after that: {books.events - books.start}"]


def _parser():
    parser = argparse.ArgumentParser(prog="fishhall")
    parser.add_argument("--data", default="data", help="the data folder")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("invoice", help="a buyer's invoice for a week")
    command.add_argument("buyer")
    command.add_argument("week")
    command = commands.add_parser("statement", help="a vessel's statement for a week")
    command.add_argument("vessel")
    command.add_argument("week")
    command = commands.add_parser("day", help="what a day brought")
    command.add_argument("day")
    commands.add_parser("clocks", help="what is on the clocks")
    commands.add_parser("crates", help="how many of our crates each buyer has")
    commands.add_parser("status", help="how the books were opened")
    return parser


def lines_for(args):
    books = office.open_books(args.data)
    if args.command == "invoice":
        return invoices.invoice(books.hall, args.buyer, weeks.checked(args.week))
    if args.command == "statement":
        return statements.statement(books, args.vessel, weeks.checked(args.week))
    if args.command == "day":
        return dayreport.day_report(books.hall, datetime.date.fromisoformat(args.day).isoformat())
    if args.command == "clocks":
        return dayreport.on_the_clocks(books.hall)
    if args.command == "crates":
        return list(invoices.crates_out(books.hall))
    return _status(books)


def main(argv):
    args = _parser().parse_args(argv)
    try:
        lines = lines_for(args)
    except ValueError as error:
        print(f"fishhall: {error}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0
