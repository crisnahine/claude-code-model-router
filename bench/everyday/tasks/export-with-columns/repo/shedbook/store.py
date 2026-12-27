"""Reads and writes the three books, which are CSV files that people also open in a spreadsheet. docs/books.md says what
each column holds."""
import csv
import datetime
import os
from typing import NamedTuple, Optional

from shedbook import dates, money
from shedbook.errors import DataError


class Item(NamedTuple):
    id: str
    name: str
    category: str
    shelf: str
    condition: str
    value: int
    deposit: int
    bought: datetime.date
    donor: str
    note: str


class Member(NamedTuple):
    id: str
    name: str
    kind: str
    joined: datetime.date
    email: str
    phone: str
    street: str


class Loan(NamedTuple):
    id: str
    item: str
    member: str
    lent: datetime.date
    due: datetime.date
    back: Optional[datetime.date]


BOOKS = {"items": Item, "members": Member, "loans": Loan}
MONEY = {"value", "deposit"}
DATES = {"bought", "joined", "lent", "due", "back"}


def _read(field, text):
    if field in MONEY:
        return money.parse(text)
    if field in DATES:
        return dates.parse(text)
    return text


def _write(field, value):
    if field in MONEY:
        return money.show(value)
    if field in DATES:
        return dates.show(value)
    return value


class Store:
    def __init__(self, folder):
        self.folder = folder
        self.items = self._load("items")
        self.members = self._load("members")
        self.loans = self._load("loans")

    def _path(self, book):
        return os.path.join(self.folder, f"{book}.csv")

    def _load(self, book):
        kind = BOOKS[book]
        entries = {}
        try:
            with open(self._path(book), encoding="utf-8", newline="") as fh:
                for number, row in enumerate(csv.DictReader(fh), 2):
                    try:
                        entry = kind(**{field: _read(field, row[field]) for field in kind._fields})
                    except (KeyError, TypeError, ValueError, DataError) as error:
                        raise DataError(f"{book}.csv, line {number}: {error}") from None
                    if entry.id in entries:
                        raise DataError(f"{book}.csv, line {number}: {entry.id} is there twice")
                    entries[entry.id] = entry
        except FileNotFoundError:
            raise DataError(f"no {book}.csv in {self.folder}") from None
        return entries

    def save(self, book):
        """Writes a new file and puts it in the old one's place, so a crash never leaves half a book."""
        fields = BOOKS[book]._fields
        path = self._path(book)
        with open(path + ".new", "w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh, lineterminator="\n")
            writer.writerow(fields)
            for entry in getattr(self, book).values():
                writer.writerow([_write(field, value) for field, value in zip(fields, entry)])
        os.replace(path + ".new", path)

    def item(self, number):
        try:
            return self.items[number.upper()]
        except KeyError:
            raise DataError(f"there is no item {number}") from None

    def member(self, number):
        try:
            return self.members[number.upper()]
        except KeyError:
            raise DataError(f"there is no member {number}") from None

    def open_loan(self, item):
        """The loan that an item is out on, or None."""
        for loan in self.loans.values():
            if loan.item == item.id and loan.back is None:
                return loan
        return None

    def open_loans_of(self, member):
        return [loan for loan in self.loans.values() if loan.member == member.id and loan.back is None]

    def next_loan_id(self):
        return f"L{max((int(number[1:]) for number in self.loans), default=0) + 1:04d}"
