"""Works out who is in which group and who has which role, by docs/access-rules.md. Everything goes through the cache.

The tags that the entries carry, one for each thing read from the directory:

  ("record", person)       the person's record: guest or not, suspended or not
  ("memberships", person)  the groups that the person is in themselves
  ("members", group)       the people and the groups that are in the group itself
  ("parents", group)       the groups that the group itself is nested in
  ("folder", folder)       the folder's record: its parent, closed or not
  ("grants", folder)       the grants on the folder itself
"""
from typing import Callable, Dict, FrozenSet, Optional, Tuple

from gatehouse import roles
from gatehouse.cache import TagCache
from gatehouse.directory import Directory, Person


class Resolver:
    def __init__(self, directory: Directory, cache: TagCache, clock: Callable[[], float]) -> None:
        self._directory, self._cache, self._clock = directory, cache, clock

    def record(self, person: str) -> Person:
        def work_out() -> Person:
            self._cache.note(("record", person))
            return self._directory.person(person)
        return self._cache.get(("record", person), work_out)

    # Upwards: from a person to their groups ---------------------------------------------------------------------------

    def groups_of(self, person: str) -> FrozenSet[str]:
        """Every group that the person counts in: their own, and for staff also those that these are nested in."""
        def work_out() -> FrozenSet[str]:
            guest = self.record(person).guest
            self._cache.note(("memberships", person))
            found = set()
            for group, until in self._directory.memberships(person):
                if self._running(until):
                    found.add(group)
                    if not guest:
                        found |= self.above(group)
            return frozenset(found)
        return self._cache.get(("groups of", person), work_out)

    def above(self, group: str) -> FrozenSet[str]:
        """The groups that the group is nested in, at any depth."""
        def work_out() -> FrozenSet[str]:
            self._cache.note(("parents", group))
            found = set()
            for parent in self._directory.parents(group):
                found.add(parent)
                found |= self.above(parent)
            return frozenset(found)
        return self._cache.get(("above", group), work_out)

    # Downwards: from a group to its people ----------------------------------------------------------------------------

    def people_in(self, group: str) -> FrozenSet[str]:
        """Every person who counts in the group: guests only if they're in it themselves."""
        def work_out() -> FrozenSet[str]:
            self._cache.note(("members", group))
            self._directory.title(group)  # raises for a group that isn't there
            own = {p for p, until in self._directory.members(group) if self._running(until)}
            return frozenset(own | self._staff_in(group))
        return self._cache.get(("people in", group), work_out)

    def _staff_in(self, group: str) -> FrozenSet[str]:
        def work_out() -> FrozenSet[str]:
            self._cache.note(("members", group))
            found = {p for p, until in self._directory.members(group)
                     if self._running(until) and not self.record(p).guest}
            for child in self._directory.subgroups(group):
                found |= self._staff_in(child)
            return frozenset(found)
        return self._cache.get(("staff in", group), work_out)

    def _running(self, until: Optional[float]) -> bool:
        """Whether a membership that ends at `until` still counts now."""
        if until is None:
            return True
        if until <= self._clock():
            return False
        self._cache.note_end(until)
        return True

    # Folders ----------------------------------------------------------------------------------------------------------

    def grants_on(self, folder: str) -> Tuple[Tuple[str, str], ...]:
        """(principal, role) for every grant that counts on the folder, its own and those from above, best role first
        where a principal has more than one."""
        def work_out() -> Tuple[Tuple[str, str], ...]:
            self._cache.note(("folder", folder))
            record = self._directory.folder(folder)
            self._cache.note(("grants", folder))
            found: Dict[str, str] = dict(self._directory.grants(folder))
            if record.parent and not record.closed:
                for principal, role in self.grants_on(record.parent):
                    found[principal] = roles.best([role, found.get(principal, role)])
            return tuple(sorted(found.items()))
        return self._cache.get(("grants on", folder), work_out)

    def role(self, person: str, folder: str) -> Optional[str]:
        """The best role that the person has on the folder, or None."""
        def work_out() -> Optional[str]:
            grants = self.grants_on(folder)
            if self.record(person).suspended:
                return None
            own = {f"person:{person}"} | {f"group:{g}" for g in self.groups_of(person)}
            return roles.best(role for principal, role in grants if principal in own)
        return self._cache.get(("role", person, folder), work_out)

    def who_may_open(self, folder: str) -> Tuple[Tuple[str, str], ...]:
        """(person, role) for everybody who has a role on the folder."""
        def work_out() -> Tuple[Tuple[str, str], ...]:
            found: Dict[str, str] = {}
            for principal, role in self.grants_on(folder):
                kind, _, name = principal.partition(":")
                for person in self.people_in(name) if kind == "group" else (name,):
                    if not self.record(person).suspended:
                        found[person] = roles.best([role, found.get(person, role)])
            return tuple(sorted(found.items()))
        return self._cache.get(("who may open", folder), work_out)
