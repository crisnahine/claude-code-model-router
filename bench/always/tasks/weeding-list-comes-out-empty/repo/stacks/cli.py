"""The commands. Each prints lines of text, and a mistake in what was typed ends with exit code 2."""
import argparse
import sys

from stacks import branches, catalogue, dates, db, holds, loans, moves, stats, weeding
from stacks.errors import StacksError


def _parser():
    parser = argparse.ArgumentParser(prog="stacks", description="The stock system of Ellerwick Libraries.")
    parser.add_argument("--db", default="stacks.db", help="the database file (stacks.db)")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, text, *names, day=False):
        found = commands.add_parser(name, help=text)
        for argument in names:
            found.add_argument(argument)
        if day:
            found.add_argument("--on", metavar="DAY", help="the day to go by (today)")
        return found

    command("load", "run a file of INSERT statements", "file")
    command("find", "titles by words of author and title").add_argument("words", nargs="+")
    command("lend", "lend a copy", "barcode", "reader", "branch", day=True)
    command("renew", "renew a loan", "barcode", day=True)
    command("return", "take a copy back", "barcode", day=True)
    hold = command("hold", "place a hold on a title or on one copy", "reader", day=True)
    what = hold.add_mutually_exclusive_group(required=True)
    what.add_argument("--title", type=int, metavar="NUMBER")
    what.add_argument("--copy", metavar="BARCODE")
    hold.add_argument("--pickup", required=True, metavar="BRANCH")
    command("cancel-hold", "end a hold").add_argument("hold", type=int)
    command("holds", "the open holds to pick up at a branch", "branch")
    command("weeding", "copies that a branch may withdraw", "branch", day=True)
    command("withdraw", "take copies out of the stock").add_argument("barcodes", nargs="+")
    command("moves", "copies that another branch needs more", "branch", day=True)
    command("move", "give a copy another home branch", "barcode", "branch")
    command("never-lent", "titles that nobody ever borrowed")
    command("year", "loans of a year by branch").add_argument("year", type=int)
    return parser


def _run(conn, args):
    day = dates.parse(args.on) if getattr(args, "on", None) else dates.today()
    if args.command == "load":
        db.load(conn, args.file)
        copies = conn.execute("SELECT COUNT(*) FROM copies").fetchone()[0]
        yield f"{copies} copies in {args.db}"
    elif args.command == "find":
        for row in catalogue.find(conn, args.words):
            yield f"{row['id']}  {row['call_number']}  {row['title']} / {row['author']}  {row['on_shelf']} of {row['copies']} in"
    elif args.command == "lend":
        yield f"due {loans.lend(conn, args.barcode, args.reader, args.branch, day)}"
    elif args.command == "renew":
        yield f"due {loans.renew(conn, args.barcode, day)}"
    elif args.command == "return":
        hold = loans.take_back(conn, args.barcode, day)
        yield f"set aside for {hold['reader']} at {hold['pickup']}" if hold else "back on the shelf"
    elif args.command == "hold":
        yield f"hold {holds.place(conn, args.reader, args.pickup, day, title_id=args.title, barcode=args.copy)}"
    elif args.command == "cancel-hold":
        holds.cancel(conn, args.hold)
        yield f"hold {args.hold} cancelled"
    elif args.command == "holds":
        for row in holds.at_branch(conn, branches.check(conn, args.branch)):
            yield f"{row['id']}  {row['placed_on']}  {row['status']}  {row['reader']}  {row['title']}  {row['barcode'] or 'any copy'}"
    elif args.command == "weeding":
        branch = branches.check(conn, args.branch)
        found = weeding.candidates(conn, branch, day)
        if not found:
            yield f"nothing to withdraw at {branches.name(conn, branch)}"
        for c in found:
            yield "  ".join(
                [c.barcode, c.call_number, c.title, c.bought_on, c.last_lent or "never"] + ["last copy"] * c.last_copy
            )
    elif args.command == "withdraw":
        for barcode in args.barcodes:
            weeding.withdraw(conn, barcode)
            yield f"{barcode} withdrawn"
    elif args.command == "moves":
        branch = branches.check(conn, args.branch)
        found = moves.suggestions(conn, branch, day)
        if not found:
            yield f"nothing to move from {branches.name(conn, branch)}"
        for m in found:
            yield f"{m.barcode}  {m.call_number}  {m.title}  to {m.to}, {m.loans} loans there"
    elif args.command == "move":
        moves.move(conn, args.barcode, args.branch)
        yield f"{args.barcode} belongs to {branches.name(conn, branches.check(conn, args.branch))}"
    elif args.command == "never-lent":
        for row in stats.titles_never_lent(conn):
            yield f"{row['call_number']}  {row['title']}  since {row['since']}"
    elif args.command == "year":
        for row in stats.loans_by_branch(conn, args.year):
            yield f"{row['name']}  {row['loans']}"


def main(argv=None):
    args = _parser().parse_args(argv)
    conn = db.connect(args.db)
    try:
        with conn:
            lines = list(_run(conn, args))
    except StacksError as error:
        print(f"stacks: {error}", file=sys.stderr)
        return 2
    finally:
        conn.close()
    for line in lines:
        print(line)
    return 0
