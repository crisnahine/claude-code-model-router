"""Reads the export of the box office.

Its first line has the title and the start of the performance. Then comes a CSV table with one line for each ticket. The
tickets of a party have the same reference, and can be anywhere in the file."""
import csv
import datetime
from typing import List, NamedTuple

from frontdoor import seats


class ExportError(Exception):
    """The export can't be read."""


class Party(NamedTuple):
    ref: str
    name: str
    seats: List[seats.Seat]
    pick_up: bool


class Performance(NamedTuple):
    title: str
    starts: datetime.datetime
    parties: List[Party]


def read_export(path):
    with open(path, encoding="utf-8", newline="") as fh:
        title, _, starts = fh.readline().strip().rpartition(";")
        try:
            starts = datetime.datetime.strptime(starts, "%Y-%m-%d %H:%M")
        except ValueError:
            raise ExportError(f"{path}: the first line has no date and time") from None
        parties = {}
        for row in csv.DictReader(fh):
            if row["status"] == "returned":
                continue
            try:
                seat = seats.parse(row["seat"])
            except ValueError as error:
                raise ExportError(f"{path}: {error}") from None
            party = parties.setdefault(row["ref"], Party(row["ref"], row["name"].strip(), [], row["delivery"] == "desk"))
            party.seats.append(seat)
    return Performance(title, starts, sorted(parties.values(), key=lambda party: (party.name.casefold(), party.ref)))
