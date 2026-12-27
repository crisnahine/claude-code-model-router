"""Explains a right, for the yearly access review and for support. It asks the directory itself, not the cache: a review
is rare, and its reader wants to see how things are stored."""
from typing import Dict, List, Optional, Tuple

from gatehouse import roles
from gatehouse.directory import Directory


def _ways_up(directory: Directory, person: str, now: float) -> List[Tuple[str, ...]]:
    """Each way from the person to a group, as the groups on it from the first to the last."""
    guest = directory.person(person).guest
    ways: List[Tuple[str, ...]] = []
    ahead = [(g,) for g, until in directory.memberships(person) if until is None or now < until]
    while ahead:
        way = ahead.pop(0)
        ways.append(way)
        if not guest:
            ahead += [way + (parent,) for parent in directory.parents(way[-1])]
    return ways


def _grants(directory: Directory, folder: str) -> List[Tuple[str, str, str]]:
    """(folder with the grant, principal, role) for the folder and those above that it takes grants from."""
    found = []
    at: Optional[str] = folder
    while at:
        record = directory.folder(at)
        found += [(at, principal, role) for principal, role in directory.grants(at)]
        at = None if record.closed else record.parent
    return found


def why(directory: Directory, person: str, folder: str, now: float) -> List[Dict[str, object]]:
    """Every reason for which the person has a role on the folder, the best role first. Empty if there's none."""
    if directory.person(person).suspended:
        return []
    ways = _ways_up(directory, person, now)
    found = []
    for where, principal, role in _grants(directory, folder):
        kind, _, name = principal.partition(":")
        if kind == "person" and name == person:
            found.append({"role": role, "granted_on": where, "through": []})
        elif kind == "group":
            found += [{"role": role, "granted_on": where, "through": list(way)} for way in ways if way[-1] == name]
    found.sort(key=lambda r: (-roles.ROLES.index(r["role"]), len(r["through"]), r["through"], r["granted_on"]))
    return found


def text(directory: Directory, person: str, folder: str, now: float) -> str:
    """`why` in words, one reason per line."""
    reasons = why(directory, person, folder, now)
    if not reasons:
        return f"{person} has no role on {folder}\n"
    lines = []
    for reason in reasons:
        through = " > ".join([person] + reason["through"]) if reason["through"] else f"{person} in person"
        lines.append(f"{reason['role']} by the grant on {reason['granted_on']}: {through}")
    return "\n".join(lines) + "\n"
