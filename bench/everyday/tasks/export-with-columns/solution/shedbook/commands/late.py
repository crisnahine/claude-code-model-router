"""shedbook late: what should be back by now."""
import sys

from shedbook import fees, values
from shedbook.columns import columns_of
from shedbook.rows import rows_of
from shedbook.writers import write


def add(commands):
    parser = commands.add_parser("late", help="list the loans that are late",
                                 description="List the loans that are late, the latest first.")
    parser.add_argument("--kind", metavar="NAMES",
                        help="only loans to members of these kinds, separated by commas (default: all)")
    parser.add_argument("--private", action="store_true", help="show the names of the members too (default: no)")
    return parser


def late_rows(store, today):
    rows = [row for row in rows_of(store, "loans", today) if row["back"] is None and row["days_late"]]
    return sorted(rows, key=lambda row: (-row["days_late"], row["id"]))


def run(args, store, today):
    rows = late_rows(store, today)
    if args.kind is not None:
        wanted = values.names(args.kind, list(fees.RATES), "--kind")
        rows = [row for row in rows if store.members[row["member"]].kind in wanted]
    write("text", "loans", rows, sys.stdout, columns_of("loans", args.private))
