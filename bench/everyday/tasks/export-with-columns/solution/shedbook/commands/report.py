"""shedbook report: the sheet that hangs in the shed for the week."""
import datetime
import sys

from shedbook import dates
from shedbook.columns import columns_of
from shedbook.commands.late import late_rows
from shedbook.rows import rows_of
from shedbook.writers import write


def add(commands):
    parser = commands.add_parser("report", help="print the sheet for the week",
                                 description="Print what is due this week and what is late.")
    parser.add_argument("--private", action="store_true", help="show the names of the members too (default: no)")
    return parser


def run(args, store, today):
    monday = dates.monday_of(today)
    sunday = monday + datetime.timedelta(days=6)
    due = [row for row in rows_of(store, "loans", today) if row["back"] is None and today <= row["due"] <= sunday]
    print(f"Tarnbrook Tool Library, week of {monday}\n")
    columns = columns_of("loans", args.private)
    print("Due this week\n")
    write("text", "loans", sorted(due, key=lambda row: (row["due"], row["id"])), sys.stdout, columns)
    print("\nLate\n")
    write("text", "loans", late_rows(store, today), sys.stdout, columns)
