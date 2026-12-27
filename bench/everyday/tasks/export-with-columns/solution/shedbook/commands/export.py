"""shedbook export: a whole table, for a spreadsheet or another program."""
import sys

from shedbook import dates
from shedbook.columns import COLUMNS, columns_of, pick
from shedbook.errors import UsageError
from shedbook.rows import rows_of
from shedbook.writers import WRITERS, write


def add(commands):
    parser = commands.add_parser("export", help="write out a whole table",
                                 description="Write out the items, the members or the loans.")
    parser.add_argument("table", metavar="TABLE", choices=list(COLUMNS), help="items, members or loans")
    parser.add_argument("--columns", metavar="NAMES",
                        help="only these columns, in this order, separated by commas (default: all)")
    parser.add_argument("--format", metavar="FORMAT", choices=list(WRITERS), default="csv",
                        help="how to write it: csv, json or text (default: csv)")
    parser.add_argument("--out", metavar="FILE", help="the file to write to (default: the screen)")
    parser.add_argument("--private", action="store_true",
                        help="put in what people told us about themselves too (default: no)")
    parser.add_argument("--since", metavar="DATE", help="only loans made on this day or later (default: all)")
    return parser


def run(args, store, today):
    since = None
    if args.since is not None:
        since = dates.from_option(args.since, "--since")
        if args.table != "loans":
            raise UsageError(f"--since: {args.table} have no day of a loan, only loans do")
    if args.columns is None:
        columns = columns_of(args.table, args.private)
    else:
        columns = pick(args.table, args.columns, "--columns", args.private)
    rows = sorted(rows_of(store, args.table, today), key=lambda row: row["id"])
    if since:
        rows = [row for row in rows if row["lent"] >= since]
    if args.out is None:
        write(args.format, args.table, rows, sys.stdout, columns)
        return
    with open(args.out, "w", encoding="utf-8", newline="") as out:
        write(args.format, args.table, rows, out, columns)
    print(f"{len(rows)} {args.table} written to {args.out}", file=sys.stderr)
