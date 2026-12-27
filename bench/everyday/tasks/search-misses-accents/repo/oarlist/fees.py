"""What members pay for a year (docs/fees.md)."""
import json

from . import dates
from .errors import OarlistError

CHILD = 17
SECOND_HALF = (7, 1)


def load(folder):
    with open(folder / "fees.json", encoding="utf-8") as file:
        return {int(year): kinds for year, kinds in json.load(file).items()}


def for_year(table, year):
    if year not in table:
        raise OarlistError(f"fees.json has no fees for {year}")
    return table[year]


def fee(member, year, full):
    """The cents that a member pays for the year. `full` has the full fee of each kind."""
    start, end = dates.first_of_year(year), dates.last_of_year(year)
    if member.joined > end or (member.left is not None and member.left < start):
        return 0
    parts = 1
    if dates.age_on(member.born, start) <= CHILD:
        parts *= 2
    if member.joined.year == year and (member.joined.month, member.joined.day) >= SECOND_HALF:
        parts *= 2
    return -(-full[member.kind] // parts)


def report(members, year, full):
    """(member, cents) for each member who pays something."""
    lines = [(member, fee(member, year, full)) for member in members]
    return [(member, cents) for member, cents in lines if cents]
