"""The export for the accountants: a row for each order."""
import csv
import io
from datetime import date

from . import archive, branches, clock, vat
from .errors import DaybookError

COLUMNS = ["date", "order", "source", "placed_at", "kind", "total", "vat"]


def report(data, branch_id: str, first: date, last: date) -> list:
    branch = branches.get(data, branch_id)
    branches.require_open(branch, first)
    if last < first:
        raise DaybookError(f"{last} is before {first}")
    rates = vat.load(data, branch.country)
    rows = []
    for order in archive.of_days(data, branch, first, last):
        day = clock.day_of(branch, order.placed_at)
        rows.append({"date": str(day), "order": order.number, "source": order.source,
                     "placed_at": clock.format_moment(order.placed_at), "kind": order.kind, "total": order.total,
                     "vat": vat.of(order, rates.on(day))})
    return rows


def show(data, made: list) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(made)
    return out.getvalue().rstrip("\n")
