"""The age groups for the race office (docs/squads.md)."""
from . import dates

GROUPS = (("J14", 14), ("J16", 16), ("J18", 18), ("U23", 22), ("S", 39), ("M", None))


def group(born, year):
    """The group of the age that somebody reaches in the year."""
    age = year - born.year
    for name, oldest in GROUPS:
        if oldest is None or age <= oldest:
            return name


def report(register, year):
    """For each club, how many rowers it has in each group."""
    start = dates.first_of_year(year)
    table = {code: {name: 0 for name, _ in GROUPS} for code in register.clubs}
    for member in register.members:
        if member.kind == "rower" and member.is_member_on(start):
            table[member.club][group(member.born, year)] += 1
    return table


def show(table):
    lines = ["club" + "".join(f"{name:>5}" for name, _ in GROUPS)]
    lines += [f"{code:<4}" + "".join(f"{number:>5}" for number in row.values()) for code, row in table.items()]
    return "\n".join(lines)
