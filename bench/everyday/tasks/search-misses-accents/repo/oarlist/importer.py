"""Taking a club's file of new members into the register (docs/import.md)."""
import csv
import datetime as dt

from . import clubs, dates
from .errors import OarlistError
from .register import KINDS, Member

COLUMNS = ("first_name", "surname", "born", "town", "email", "kind")
NEEDED = ("first_name", "surname", "born", "town")


def read(path):
    """(line, values) for each row of the file, without the spaces around a value."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as file:
            rows = csv.DictReader(file)
            missing = [column for column in COLUMNS if column not in (rows.fieldnames or ())]
            if missing:
                raise OarlistError(f"{path.name}: no column {', '.join(missing)}")
            found = [(rows.line_num, {column: (row[column] or "").strip() for column in COLUMNS}) for row in rows]
    except (OSError, UnicodeDecodeError) as error:
        raise OarlistError(f"can't read {path}: {error}") from None
    return [(line, row) for line, row in found if any(row.values())]


def problems_of(row, on):
    """What is wrong with a row taken by itself."""
    problems = [f"no {column}" for column in NEEDED if not row[column]]
    if row["born"]:
        try:
            if dates.parse(row["born"]) > on:
                problems.append(f"born after {on}")
        except OarlistError as error:
            problems.append(str(error))
    if row["kind"] not in KINDS:
        problems.append(f"no such kind: {row['kind']!r}")
    return problems


def already_there(members, row):
    """The member of the club who is this very person, or None."""
    for member in members:
        if str(member.born) != row["born"]:
            continue
        same_mail = row["email"] and member.email.casefold() == row["email"].casefold()
        if same_mail or (member.first_name, member.surname) == (row["first_name"], row["surname"]):
            return member
    return None


def take_over(register, path, code, on):
    """Add the members of a file to the register, and give them back."""
    club = clubs.named(register.clubs, code)
    here = register.of_club(club.code)
    rows, problems = read(path), []
    for line, row in rows:
        found = problems_of(row, on)
        same = already_there(here, row)
        if same:
            found.append(f"is in the club already, as {same.number}")
        problems += [f"line {line}: {problem}" for problem in found]
    if problems:
        raise OarlistError(f"{path.name} was not taken over: " + "; ".join(problems))
    number, joined = register.next_number(), on + dt.timedelta(days=1)
    new = [Member(number=f"M{number + n:04}", club=club.code, joined=joined, **dict(row, born=dates.parse(row["born"])))
           for n, (_, row) in enumerate(rows)]
    register.add(new)
    return new
