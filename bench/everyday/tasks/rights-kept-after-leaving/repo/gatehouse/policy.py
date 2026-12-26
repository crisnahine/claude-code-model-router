"""Which changes are allowed (docs/access-rules.md). Everything here reads the directory itself, never the cache."""
from typing import Iterable, Set

from gatehouse.directory import Directory
from gatehouse.errors import PolicyError, Unknown

HR_PREFIX = "unit-"  # groups that the HR system keeps
MAX_DEPTH = 8


def is_unit(group: str) -> bool:
    return group.startswith(HR_PREFIX)


def _reach(start: Iterable[str], step) -> Set[str]:
    found: Set[str] = set()
    ahead = list(start)
    while ahead:
        one = ahead.pop()
        if one not in found:
            found.add(one)
            ahead += step(one)
    return found


def depth_below(directory: Directory, group: str) -> int:
    """How many groups are on the longest way down from the group, itself included."""
    return 1 + max((depth_below(directory, child) for child in directory.subgroups(group)), default=0)


def depth_above(directory: Directory, group: str) -> int:
    return 1 + max((depth_above(directory, parent) for parent in directory.parents(group)), default=0)


def check_nest(directory: Directory, child: str, parent: str) -> None:
    for group in (child, parent):
        directory.title(group)
    if is_unit(parent):
        raise PolicyError(f"{parent} is kept by HR: only the HR export puts groups into it")
    if child == parent or parent in _reach([child], directory.subgroups):
        raise PolicyError(f"{child} can't go into {parent}, which is in {child} already")
    if depth_above(directory, parent) + depth_below(directory, child) > MAX_DEPTH:
        raise PolicyError(f"{child} in {parent} would nest more than {MAX_DEPTH} groups")


def check_unnest(directory: Directory, child: str, parent: str) -> None:
    if is_unit(parent):
        raise PolicyError(f"{parent} is kept by HR: only the HR export takes groups out of it")
    if child not in directory.subgroups(parent):
        raise Unknown(f"{child} isn't nested in {parent}")


def check_delete(directory: Directory, group: str) -> None:
    directory.title(group)
    if is_unit(group):
        raise PolicyError(f"{group} is kept by HR: it goes when it's gone from the HR export")


def check_group_id(directory: Directory, group: str) -> None:
    if is_unit(group):
        raise PolicyError(f"ids that start with {HR_PREFIX!r} are for the HR export")
    if not group or ":" in group or group != group.strip():
        raise PolicyError(f"not an id for a group: {group!r}")
    if group in directory.groups():
        raise PolicyError(f"there is a group {group!r} already")
