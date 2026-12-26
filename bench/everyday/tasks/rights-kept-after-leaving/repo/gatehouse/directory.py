"""Our side of the company directory: people, groups and folders.

The directory is a server at head office. Every method under "Reads" is a round trip to it and counts in `reads`, which
the dashboards show. In this repository, and in the tests, the far side is a few dicts in memory. The directory stores
what it's told. Whether a change makes sense is for `policy` to say, before."""
from dataclasses import dataclass
from typing import Any, Dict, Optional, Set, Tuple

from gatehouse.errors import Unknown


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    guest: bool = False
    suspended: bool = False


@dataclass(frozen=True)
class Folder:
    id: str
    title: str
    parent: Optional[str] = None
    closed: bool = False  # a closed folder takes no grants from its parent


class Directory:
    def __init__(self) -> None:
        self.reads = 0
        self._people: Dict[str, Person] = {}
        self._groups: Dict[str, str] = {}                      # id to title
        self._members: Dict[str, Dict[str, Optional[int]]] = {}  # group to person to the moment it ends, or None
        self._subgroups: Dict[str, Set[str]] = {}
        self._folders: Dict[str, Folder] = {}
        self._grants: Dict[str, Dict[str, str]] = {}           # folder to "group:x" or "person:y" to role

    # Reads ------------------------------------------------------------------------------------------------------------

    def person(self, person: str) -> Person:
        self.reads += 1
        if person not in self._people:
            raise Unknown(f"no such person: {person!r}")
        return self._people[person]

    def people(self) -> Tuple[str, ...]:
        self.reads += 1
        return tuple(sorted(self._people))

    def groups(self) -> Tuple[str, ...]:
        self.reads += 1
        return tuple(sorted(self._groups))

    def title(self, group: str) -> str:
        self.reads += 1
        if group not in self._groups:
            raise Unknown(f"no such group: {group!r}")
        return self._groups[group]

    def memberships(self, person: str) -> Tuple[Tuple[str, Optional[int]], ...]:
        """The groups that a person is in themselves, each with the moment it ends, or None."""
        self.reads += 1
        return tuple((g, self._members[g][person]) for g in sorted(self._members) if person in self._members[g])

    def members(self, group: str) -> Tuple[Tuple[str, Optional[int]], ...]:
        """The people who are in the group themselves, each with the moment it ends, or None."""
        self.reads += 1
        return tuple(sorted(self._members.get(group, {}).items()))

    def subgroups(self, group: str) -> Tuple[str, ...]:
        """The groups nested in the group itself."""
        self.reads += 1
        return tuple(sorted(self._subgroups.get(group, ())))

    def parents(self, group: str) -> Tuple[str, ...]:
        """The groups that the group itself is nested in."""
        self.reads += 1
        return tuple(sorted(p for p, children in self._subgroups.items() if group in children))

    def folder(self, folder: str) -> Folder:
        self.reads += 1
        if folder not in self._folders:
            raise Unknown(f"no such folder: {folder!r}")
        return self._folders[folder]

    def folders(self) -> Tuple[str, ...]:
        self.reads += 1
        return tuple(sorted(self._folders))

    def grants(self, folder: str) -> Tuple[Tuple[str, str], ...]:
        """(principal, role) for each grant on the folder itself. A principal is "group:x" or "person:y"."""
        self.reads += 1
        return tuple(sorted(self._grants.get(folder, {}).items()))

    def granted_to(self, principal: str) -> Tuple[str, ...]:
        """The folders with a grant to the principal."""
        self.reads += 1
        return tuple(sorted(f for f, grants in self._grants.items() if principal in grants))

    # Writes -----------------------------------------------------------------------------------------------------------

    def put_person(self, person: Person) -> None:
        self._people[person.id] = person

    def put_group(self, group: str, title: str) -> None:
        self._groups[group] = title
        self._members.setdefault(group, {})
        self._subgroups.setdefault(group, set())

    def remove_group(self, group: str) -> None:
        """Forgets the group, who and what was in it, where it was nested, and the grants it had."""
        self._groups.pop(group, None)
        self._members.pop(group, None)
        self._subgroups.pop(group, None)
        for children in self._subgroups.values():
            children.discard(group)
        for grants in self._grants.values():
            grants.pop(f"group:{group}", None)

    def put_member(self, group: str, person: str, until: Optional[int] = None) -> None:
        self._members[group][person] = until

    def remove_member(self, group: str, person: str) -> None:
        self._members[group].pop(person, None)

    def put_subgroup(self, parent: str, child: str) -> None:
        self._subgroups[parent].add(child)

    def remove_subgroup(self, parent: str, child: str) -> None:
        self._subgroups[parent].discard(child)

    def put_folder(self, folder: Folder) -> None:
        self._folders[folder.id] = folder
        self._grants.setdefault(folder.id, {})

    def put_grant(self, folder: str, principal: str, role: str) -> None:
        self._grants[folder][principal] = role

    def remove_grant(self, folder: str, principal: str) -> None:
        self._grants[folder].pop(principal, None)

    # Whole ------------------------------------------------------------------------------------------------------------

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Directory":
        """A directory with the people, groups and folders of `data` (docs/service-api.md, "Snapshots")."""
        made = cls()
        for person, p in data["people"].items():
            made.put_person(Person(person, p["name"], p.get("guest", False), p.get("suspended", False)))
        for group, g in data["groups"].items():
            made.put_group(group, g["title"])
        for group, g in data["groups"].items():
            for person, until in g.get("members", {}).items():
                made.put_member(group, person, until)
            for child in g.get("subgroups", []):
                made.put_subgroup(group, child)
        for folder, f in data["folders"].items():
            made.put_folder(Folder(folder, f["title"], f.get("parent"), f.get("closed", False)))
            for principal, role in f.get("grants", {}).items():
                made.put_grant(folder, principal, role)
        return made

    def to_dict(self) -> Dict[str, Any]:
        people = {p.id: {"name": p.name, **({"guest": True} if p.guest else {}),
                         **({"suspended": True} if p.suspended else {})} for p in self._people.values()}
        groups = {g: {"title": self._groups[g], "members": dict(sorted(self._members[g].items())),
                      "subgroups": sorted(self._subgroups[g])} for g in self._groups}
        folders = {f.id: {"title": f.title, "parent": f.parent, "closed": f.closed,
                          "grants": dict(sorted(self._grants[f.id].items()))} for f in self._folders.values()}
        return {"people": people, "groups": groups, "folders": folders}
