"""shedbook members: who borrows from us."""
import sys

from shedbook import fees, values
from shedbook.columns import columns_of
from shedbook.rows import rows_of
from shedbook.writers import write


def add(commands):
    parser = commands.add_parser("members", help="list the members", description="List the members.")
    parser.add_argument("--kind", metavar="NAMES",
                        help="only members of these kinds, separated by commas (default: all)")
    parser.add_argument("--private", action="store_true",
                        help="show what members told us about themselves too (default: no)")
    return parser


def run(args, store, today):
    rows = rows_of(store, "members", today)
    if args.kind is not None:
        wanted = values.names(args.kind, list(fees.RATES), "--kind")
        rows = [row for row in rows if row["kind"] in wanted]
    write("text", "members", rows, sys.stdout, columns_of("members", args.private))
