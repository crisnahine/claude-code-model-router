"""The members (data/members.csv, docs/data-format.md)."""
import csv
import datetime as dt
import os
import re
from dataclasses import dataclass
from typing import Optional

from . import clubs, dates
from .errors import NotFound, OarlistError

COLUMNS = ["number", "first_name", "surname", "born", "club", "town", "email", "kind", "joined", "left"]
KINDS = ("rower", "cox", "friend")
NUMBER = re.compile(r"M[0-9]{4}")


@dataclass(frozen=True)
class Member:
    number: str
    first_name: str
    surname: str
    born: dt.date
    club: str
    town: str
    email: str
    kind: str
    joined: dt.date
    left: Optional[dt.date] = None

    @property
    def name(self):
        return f"{self.first_name} {self.surname}"

    def is_member_on(self, day):
        return self.joined <= day and (self.left is None or day <= self.left)


class Register:
    """The members of a data folder and its clubs."""

    def __init__(self, folder):
        self.folder = folder
        self.clubs = clubs.load(folder)
        self.members = read(folder / "members.csv")
        self._by_number = {member.number: member for member in self.members}

    def member(self, number):
        try:
            return self._by_number[number.upper()]
        except KeyError:
            raise NotFound(f"there is no member {number!r}") from None

    def of_club(self, code=None, former=False):
        """The members of a club, or of all, in the order of their numbers."""
        club = clubs.named(self.clubs, code) if code else None
        return [m for m in self.members if (club is None or m.club == club.code) and (former or m.left is None)]

    def next_number(self):
        return int(self.members[-1].number[1:]) + 1 if self.members else 1

    def add(self, members):
        """Write a register that has these members too, and use it from now on."""
        everybody = self.members + list(members)
        write(self.folder / "members.csv", everybody)
        self.members = everybody
        self._by_number = {member.number: member for member in everybody}


def read(path):
    with open(path, encoding="utf-8", newline="") as file:
        rows = csv.DictReader(file)
        if rows.fieldnames != COLUMNS:
            raise OarlistError(f"{path.name} doesn't have the columns of a register")
        return [_member(row) for row in rows]


def _member(row):
    if not NUMBER.fullmatch(row["number"]):
        raise OarlistError(f"{row['number']!r} is not a member number")
    fields = dict(row, born=dates.parse(row["born"]), joined=dates.parse(row["joined"]), left=dates.parse_or_none(row["left"]))
    return Member(**fields)


def write(path, members):
    """Put a new register in the place of the old one, whole or not at all."""
    beside = path.with_suffix(".new")
    with open(beside, "w", encoding="utf-8", newline="") as file:
        rows = csv.writer(file, lineterminator="\n")
        rows.writerow(COLUMNS)
        for member in members:
            rows.writerow(["" if getattr(member, column) is None else str(getattr(member, column)) for column in COLUMNS])
    os.replace(beside, path)
