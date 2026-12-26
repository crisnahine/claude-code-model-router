"""shedbook items: what we have."""
import sys

from shedbook import values
from shedbook.columns import columns_of
from shedbook.rows import rows_of
from shedbook.writers import write


def add(commands):
    parser = commands.add_parser("items", help="list the items", description="List the items.")
    parser.add_argument("--category", metavar="NAMES",
                        help="only items of these categories, separated by commas (default: all)")
    parser.add_argument("--free", action="store_true", help="only items that can be lent now (default: no)")
    return parser


def run(args, store, today):
    rows = rows_of(store, "items", today)
    if args.category is not None:
        wanted = values.names(args.category, sorted({row["category"] for row in rows}), "--category")
        rows = [row for row in rows if row["category"] in wanted]
    if args.free:
        rows = [row for row in rows if not row["out"] and row["condition"] != "broken"]
    write("text", "items", rows, sys.stdout, columns_of("items"))
