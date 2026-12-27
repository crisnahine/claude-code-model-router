"""Web orders: data/web/<date>.csv, one file per UTC date for all branches."""
import csv
from datetime import datetime

from . import clock
from .errors import BadData, DaybookError
from .orders import Order

COLUMNS = ["order", "branch", "placed_at", "kind", "total"]


def rows(path):
    """(line number, row) for each order in a file."""
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise BadData(path, 1, f"the columns should be {','.join(COLUMNS)}")
        for row in reader:
            yield reader.line_num, row


def order(path, line, row) -> Order:
    if None in row or None in row.values():
        raise BadData(path, line, "wrong number of columns")
    if row["kind"] not in ("sale", "refund") or not row["total"].isdigit():
        raise BadData(path, line, "not an order")
    try:
        placed_at = clock.parse_moment(row["placed_at"])
    except DaybookError as error:
        raise BadData(path, line, str(error)) from None
    return Order(row["order"], "web", placed_at, row["kind"], int(row["total"]))


def read(data, branch, start: datetime, end: datetime) -> list:
    """The branch's orders in the files that the time from start to end needs."""
    found = []
    for day in clock.dates_between(start, end):
        path = data / "web" / f"{day}.csv"
        if path.exists():
            found += [order(path, line, row) for line, row in rows(path) if row["branch"] == branch.id]
    return found
