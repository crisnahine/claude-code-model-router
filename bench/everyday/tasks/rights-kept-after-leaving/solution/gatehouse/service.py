"""The one class that the plan room, the mailer and the pages talk to. docs/service-api.md describes its methods."""
import time
from typing import Any, Callable, Dict, List, Optional

from gatehouse import changes, policy, roles, sync
from gatehouse.audit import Audit
from gatehouse.cache import TagCache
from gatehouse.directory import Directory, Folder, Person
from gatehouse.errors import PolicyError, Unknown
from gatehouse.resolver import Resolver

HOUR = 3600


class Gatehouse:
    def __init__(self, directory: Directory, clock: Callable[[], float] = time.time, ttl: float = HOUR,
                 size: int = 50_000) -> None:
        self.directory = directory
        self.audit = Audit(clock)
        self.cache = TagCache(clock, ttl, size)
        self._clock = clock
        self._resolver = Resolver(directory, self.cache, clock)

    # Questions --------------------------------------------------------------------------------------------------------

    def role(self, person: str, folder: str) -> Optional[str]:
        """The role that the person has on the folder, or None."""
        return self._resolver.role(person, folder)

    def may(self, person: str, action: str, folder: str) -> bool:
        """Whether the person may do `action` with what's in the folder."""
        return roles.allows(self.role(person, folder), action)

    def groups_of(self, person: str) -> List[str]:
        """Every group that the person counts in, in order of ids."""
        return sorted(self._resolver.groups_of(person))

    def people_in(self, group: str) -> List[str]:
        """Every person who counts in the group, in order of ids."""
        return sorted(self._resolver.people_in(group))

    def who_may_open(self, folder: str) -> Dict[str, str]:
        """Everybody with a role on the folder, each with that role."""
        return dict(self._resolver.who_may_open(folder))

    # Changes ----------------------------------------------------------------------------------------------------------

    def join(self, person: str, group: str, until: Optional[int] = None) -> None:
        """Puts a person into a group, for good or until a moment. Whoever is in it already gets the new end."""
        self.directory.person(person)
        self.directory.title(group)
        self.directory.put_member(group, person, until)
        self._changed(changes.membership(person, group), "join", person, group, until)

    def leave(self, person: str, group: str) -> None:
        """Takes a person out of a group."""
        if group not in {g for g, _ in self.directory.memberships(person)}:
            raise Unknown(f"{person} isn't in {group}")
        self.directory.remove_member(group, person)
        self._changed(changes.membership(person, group), "leave", person, group)

    def create_group(self, group: str, title: str) -> None:
        policy.check_group_id(self.directory, group)
        self.directory.put_group(group, title)
        self.audit.add("create_group", group)

    def delete_group(self, group: str) -> None:
        """Deletes a group, with its memberships, its nestings and its grants."""
        policy.check_delete(self.directory, group)
        touched = changes.group_deleted(self.directory, group)  # while the directory still has it
        self.directory.remove_group(group)
        self._changed(touched, "delete_group", group)

    def nest(self, child: str, parent: str) -> None:
        """Puts a group into another, so that its staff count in that one too."""
        policy.check_nest(self.directory, child, parent)
        self.directory.put_subgroup(parent, child)
        self._changed(changes.nested(child, parent), "nest", child, parent)

    def unnest(self, child: str, parent: str) -> None:
        """Takes a group out of another."""
        policy.check_unnest(self.directory, child, parent)
        self.directory.remove_subgroup(parent, child)
        self._changed(changes.unnested(child, parent), "unnest", child, parent)

    def grant(self, principal: str, folder: str, role: str) -> None:
        """Gives a group ("group:x") or a person ("person:y") a role on a folder, in place of one it had there."""
        kind, _, name = principal.partition(":")
        if kind == "group":
            self.directory.title(name)
        elif kind == "person":
            self.directory.person(name)
        else:
            raise PolicyError(f"not a principal: {principal!r}")
        self.directory.folder(folder)
        self.directory.put_grant(folder, principal, roles.check(role))
        self._changed(changes.grants(folder), "grant", principal, folder, role)

    def revoke(self, principal: str, folder: str) -> None:
        """Takes back the grant that a group or a person has on the folder itself."""
        if principal not in dict(self.directory.grants(folder)):
            raise Unknown(f"{principal} has no grant on {folder}")
        self.directory.remove_grant(folder, principal)
        self._changed(changes.grants(folder), "revoke", principal, folder)

    def close(self, folder: str, closed: bool = True) -> None:
        """Closes a folder, so that it takes no grants from above, or opens it again."""
        old = self.directory.folder(folder)
        self.directory.put_folder(Folder(old.id, old.title, old.parent, closed))
        self._changed(changes.folder(folder), "close" if closed else "open", folder)

    def suspend(self, person: str) -> None:
        self._suspend(person, True)

    def reinstate(self, person: str) -> None:
        self._suspend(person, False)

    def _suspend(self, person: str, suspended: bool) -> None:
        old = self.directory.person(person)
        self.directory.put_person(Person(old.id, old.name, old.guest, suspended))
        self._changed(changes.record(person), "suspend" if suspended else "reinstate", person)

    def sync(self, export: Dict[str, Any]) -> Dict[str, Any]:
        """Takes over an export of the HR system (docs/hr-sync.md) and returns the report of what it changed."""
        report, touched = sync.take_over(self.directory, export)
        self._changed(touched, "sync", export["as_of"])
        return report

    def _changed(self, tags: changes.Tags, what: str, *args: Any) -> None:
        self.cache.drop(tags)
        self.audit.add(what, *args)
