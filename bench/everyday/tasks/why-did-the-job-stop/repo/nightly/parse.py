"""Reads a feed file. docs/feed-format.md describes it."""
import csv
import datetime as dt
from decimal import Decimal, InvalidOperation
from typing import NamedTuple

from .meters import LITRES

FIELDS = ["meter", "read_on", "value", "unit", "note", "crew"]
IN_LITRES = {"m3": LITRES, "l": 1}


class Reading(NamedTuple):
    meter: str
    read_on: str
    value_l: int
    note: str


class Contents(NamedTuple):
    readings: list       # what goes to the database, in the order of the file
    turned_down: list    # (line number, why)
    no_access: int
    replaced: int


def reading(row, meters):
    """The reading in a row of the file. Raises ValueError with the reason to turn the row down."""
    number = row["meter"].strip().upper()
    if number not in meters:
        raise ValueError("unknown meter")
    meter = meters[number]
    try:
        day = dt.date.fromisoformat(row["read_on"].strip())
    except ValueError:
        raise ValueError("no date") from None
    if meter.removed_on and meter.removed_on <= day.isoformat():
        raise ValueError("the meter was removed")
    if row["unit"].strip() not in IN_LITRES:
        raise ValueError("unknown unit")
    try:
        value = Decimal(row["value"].strip().replace(",", "."))
    except InvalidOperation:
        raise ValueError("no number") from None
    if not value.is_finite() or value < 0:
        raise ValueError("no number")
    value_l = int(value * IN_LITRES[row["unit"].strip()])
    if value_l >= meter.span_l:
        raise ValueError("more digits than the counter has")
    return Reading(number, day.isoformat(), value_l, row["note"].strip().upper())


def read_feed(path, meters):
    """The contents of a feed file, for the meters of its area by number."""
    found, turned_down, no_access, replaced = {}, [], 0, 0
    with open(path, encoding="utf-8", newline="") as fh:
        rows = csv.DictReader(fh, delimiter=";")
        if rows.fieldnames != FIELDS:
            raise ValueError(f"the header is {rows.fieldnames}")
        for row in rows:
            if (row["note"] or "").strip().upper() == "NA":
                no_access += 1
                continue
            try:
                item = reading(row, meters)
            except ValueError as why:
                turned_down.append((rows.line_num, str(why)))
                continue
            replaced += found.pop(item.meter, None) is not None
            found[item.meter] = item
    return Contents(list(found.values()), turned_down, no_access, replaced)
