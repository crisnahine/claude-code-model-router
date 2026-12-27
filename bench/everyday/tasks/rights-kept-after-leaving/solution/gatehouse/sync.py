"""Takes over the nightly export of the HR system. docs/hr-sync.md has its format and its rules.

The whole export is checked first, so a bad one changes nothing. What was touched is collected and handed back in one
piece: `service` drops it from the cache when all is done."""
from typing import Any, Dict, List, Optional, Tuple

from gatehouse import changes
from gatehouse.directory import Directory, Person
from gatehouse.errors import SyncError
from gatehouse.policy import is_unit

Report = Dict[str, Any]


def _units(export: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """The export's units by id. Raises SyncError if they don't make a tree."""
    units: Dict[str, Dict[str, Any]] = {}
    for unit in export["units"]:
        if not is_unit(unit["id"]):
            raise SyncError(f"not an id for a unit: {unit['id']!r}")
        if unit["id"] in units:
            raise SyncError(f"{unit['id']} is in the export twice")
        units[unit["id"]] = unit
    for start in units:
        seen, at = {start}, units[start]["parent"]
        while at is not None:
            if at not in units:
                raise SyncError(f"{start} is below {at}, which isn't in the export")
            if at in seen:
                raise SyncError(f"{start} is below itself")
            seen.add(at)
            at = units[at]["parent"]
    return units


def _parent_unit(directory: Directory, unit: str) -> Optional[str]:
    return next((p for p in directory.parents(unit) if is_unit(p)), None)


def take_over(directory: Directory, export: Dict[str, Any]) -> Tuple[Report, changes.Tags]:
    """Brings the units in line with `export`. Returns the report, and the tags of all that changed."""
    units = _units(export)
    touched: changes.Tags = set()
    there = [g for g in directory.groups() if is_unit(g)]
    report: Report = {"as_of": export["as_of"], "created": [], "deleted": [], "moved": [], "joined": 0, "left": 0,
                      "suspended": [], "reinstated": [], "skipped": []}

    for unit, data in sorted(units.items()):
        if unit not in there:
            directory.put_group(unit, data["title"])
            report["created"].append(unit)
    moves = _moves(directory, units)
    for unit, old, _ in moves:
        if old:
            directory.remove_subgroup(old, unit)
            touched |= changes.unnested(unit, old)
    for unit, _, new in moves:
        if new:
            directory.put_subgroup(new, unit)
            touched |= changes.nested(unit, new)
        if unit not in report["created"]:
            report["moved"].append(unit)

    known = set(directory.people())
    placed = set()
    for unit, data in sorted(units.items()):
        listed = {p for p in data["staff"] if p in known}
        report["skipped"] += [p for p in data["staff"] if p not in known]
        placed |= listed
        touched |= _staff(directory, unit, listed, report)
    for unit in there:
        if unit not in units:
            touched |= changes.group_deleted(directory, unit)
            directory.remove_group(unit)
            report["deleted"].append(unit)
    touched |= _suspensions(directory, known, placed, report)
    report["skipped"].sort()
    return report, touched


def _moves(directory: Directory, units: Dict[str, Dict[str, Any]]) -> List[Tuple[str, Optional[str], Optional[str]]]:
    """(unit, the unit it's in now, the unit it belongs in) for every unit where the two differ."""
    found = []
    for unit, data in sorted(units.items()):
        now = _parent_unit(directory, unit)
        if now != data["parent"]:
            found.append((unit, now, data["parent"]))
    return found


def _staff(directory: Directory, unit: str, listed: set, report: Report) -> changes.Tags:
    """Brings the staff of one unit in line. Guests aren't HR's business and stay."""
    touched: changes.Tags = set()
    now = dict(directory.members(unit))
    for person in sorted(listed):
        if person not in now or now[person] is not None:
            directory.put_member(unit, person)
            touched |= changes.membership(person, unit)
            report["joined"] += person not in now
    for person in sorted(set(now) - listed):
        if not directory.person(person).guest:
            directory.remove_member(unit, person)
            touched |= changes.membership(person, unit)
            report["left"] += 1
    return touched


def _suspensions(directory: Directory, known: set, placed: set, report: Report) -> changes.Tags:
    """Suspends staff whom no unit lists any more, and reinstates those who are listed again."""
    touched: changes.Tags = set()
    for person in sorted(known):
        record = directory.person(person)
        away = person not in placed
        if not record.guest and record.suspended != away:
            directory.put_person(Person(record.id, record.name, record.guest, away))
            touched |= changes.record(person)
            report["suspended" if away else "reinstated"].append(person)
    return touched
