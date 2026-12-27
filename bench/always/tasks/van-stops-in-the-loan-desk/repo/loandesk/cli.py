"""The commands. docs/commands.md has what each of them prints."""
import argparse
import sys

from loandesk import branches, closing, days, db, holds, letters, loans, reports, stock
from loandesk.errors import DeskError


def _parser():
    parser = argparse.ArgumentParser(prog="loandesk", description="The loan desk of the Tarnbeck Libraries.")
    parser.add_argument("--db", default="loandesk.db", help="the database file (loandesk.db)")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def command(run, text, *arguments, on=False, **options):
        found = commands.add_parser(run.__name__.strip("_").replace("_", "-"), help=text)
        for argument in arguments:
            found.add_argument(argument)
        for name, needed in options.items():
            found.add_argument(f"--{name}", required=needed, metavar="CODE")
        if on:
            found.add_argument("--on", required=True, metavar="DAY")
        found.set_defaults(run=run)
        return found

    command(add_copy, "add a copy", "barcode", "kind", "branch", "title")
    command(add_reader, "add a reader", "number", "name")
    command(lend, "lend a copy", "barcode", "reader", at=True, on=True)
    command(renew, "renew a loan", "barcode", on=True)
    command(return_, "take a copy back", "barcode", at=True, on=True)
    command(hold, "place a hold", "barcode", "reader", pickup=True, on=True)
    command(cancel_hold, "end a hold", "hold", on=True)
    command(nightly, "what has to be done in the night before a day", "day")
    command(close, "enter a closing day", "day", "reason", branch=False)
    command(letters_, "the letters that go out on a day", "day")
    command(overdue, "the loans that are overdue on a day", "day")
    command(loans_, "what a reader has", "reader")
    command(holds_, "the open holds to pick up at a branch", "branch")
    command(branches_, "the branches")
    command(stock_, "how many copies belong to each branch")
    command(year, "how many loans began at each branch in a year", "year")
    return parser


def _number(text, what):
    if not text.isdigit():
        raise DeskError(f"not {what}: {text}")
    return int(text)


def add_copy(conn, args):
    stock.add_copy(conn, args.barcode, args.kind, args.branch, args.title)
    yield f"{args.barcode} added"


def add_reader(conn, args):
    stock.add_reader(conn, args.number, args.name)
    yield f"{args.number} added"


def lend(conn, args):
    yield f"due {loans.lend(conn, args.barcode, args.reader, args.at, days.parse(args.on))}"


def renew(conn, args):
    yield f"due {loans.renew(conn, args.barcode, days.parse(args.on))}"


def return_(conn, args):
    found = loans.take_back(conn, args.barcode, args.at, days.parse(args.on))
    if found is None:
        yield "back on the shelf"
    else:
        yield f"for {found['reader']} at {found['pickup']} until {found['keep_until']}"


def hold(conn, args):
    found = holds.place(conn, args.barcode, args.reader, args.pickup, days.parse(args.on))
    yield f"hold {found['id']}" + (f" ready until {found['keep_until']}" if found["status"] == "ready" else "")


def cancel_hold(conn, args):
    number = _number(args.hold, "the number of a hold")
    holds.cancel(conn, number, days.parse(args.on))
    yield f"hold {number} cancelled"


def nightly(conn, args):
    for number in holds.lapse(conn, days.parse(args.day)):
        yield f"hold {number} lapsed"


def close(conn, args):
    day = days.parse(args.day)
    yield f"closed on {day}, {closing.close(conn, day, args.reason, args.branch)} loans moved"


def letters_(conn, args):
    for which, loan in letters.going_out(conn, days.parse(args.day)):
        yield f"{which}  {loan['barcode']}  {loan['reader']}  {loan['name']}  due {loan['due_on']}"


def overdue(conn, args):
    for loan in reports.overdue(conn, days.parse(args.day)):
        yield f"{loan['barcode']}  {loan['reader']}  {loan['name']}  due {loan['due_on']}"


def loans_(conn, args):
    for loan in loans.of_reader(conn, args.reader):
        yield f"{loan['barcode']}  due {loan['due_on']}  {loan['title']}"


def holds_(conn, args):
    for row in holds.at_branch(conn, args.branch):
        until = f"  until {row['keep_until']}" if row["status"] == "ready" else ""
        yield f"{row['id']}  {row['status']}  {row['barcode']}  {row['reader']}{until}"


def branches_(conn, args):
    for row in branches.listed(conn):
        yield "  ".join(row)


def stock_(conn, args):
    for row in reports.stock(conn):
        yield f"{row['code']}  {row['name']}  {row['copies']}"


def year(conn, args):
    for row in reports.year(conn, _number(args.year, "a year")):
        yield f"{row['name']}  {row['loans']}"


def main(argv=None):
    args = _parser().parse_args(argv)
    conn = db.connect(args.db)
    try:
        with conn:
            lines = list(args.run(conn, args))
    except DeskError as error:
        print(f"loandesk: {error}", file=sys.stderr)
        return 2
    finally:
        conn.close()
    for line in lines:
        print(line)
    return 0
