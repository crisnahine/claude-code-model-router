"""What each change of the directory touches, as the tags of `resolver`. `service` drops them from the cache."""
from typing import Set, Tuple

from gatehouse.directory import Directory

Tags = Set[Tuple[str, str]]


def membership(person: str, group: str) -> Tags:
    """A person joined or left a group, or the end of the membership moved."""
    return {("memberships", person), ("members", group)}


def nested(child: str, parent: str) -> Tags:
    """A group was put into another."""
    return {("parents", child), ("members", parent)}


def unnested(child: str, parent: str) -> Tags:
    """A group was taken out of another."""
    return nested(child, parent)


def group_deleted(directory: Directory, group: str) -> Tags:
    """A group is gone, with all that was in it, everything it was nested in and all its grants."""
    tags = {("members", group), ("parents", group)}
    for person, _ in directory.members(group):
        tags |= membership(person, group)
    for child in directory.subgroups(group):
        tags.add(("parents", child))
    for parent in directory.parents(group):
        tags.add(("members", parent))
    for folder in directory.granted_to(f"group:{group}"):
        tags.add(("grants", folder))
    return tags


def grants(folder: str) -> Tags:
    """A folder got a grant, lost one, or one has another role now."""
    return {("grants", folder)}


def folder(folder: str) -> Tags:
    """A folder was closed or opened."""
    return {("folder", folder)}


def record(person: str) -> Tags:
    """A person was suspended or reinstated."""
    return {("record", person)}
