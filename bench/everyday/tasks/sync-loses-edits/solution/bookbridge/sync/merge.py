"""One entry out of two: what the desk has, what the phones have, and what each had after the last sync."""
import datetime

from .. import fields


def merged(before, desk, rounds):
    """The fields that the desk should hold. `before` has, for "desk" and "rounds", the fields after the last sync."""
    found = {}
    for field in fields.TEXTS:
        found[field] = _text(field, before, desk, rounds)
    for field in fields.LISTS:
        found[field] = _list(before["rounds"][field], desk["fields"][field], rounds["fields"][field])
    return found


def _text(field, before, desk, rounds):
    ours, theirs = desk["fields"][field], rounds["fields"][field]
    if theirs == before["rounds"][field]:
        return ours
    if ours == before["desk"][field]:
        return theirs
    return theirs if _moment(rounds["changed"][field]) > _moment(desk["changed"][field]) else ours


def _list(before, ours, theirs):
    """The desk's list with what was done to the phones' one."""
    removed = [item for item in before if item not in theirs]
    added = [item for item in theirs if item not in before]
    found = [item for item in ours if item not in removed]
    return found + [item for item in added if item not in found]


def _moment(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def times_of(found, desk, rounds):
    """When each field was edited, taken from the book whose value it has."""
    return {field: (desk if found[field] == desk["fields"][field] else rounds)["changed"][field] for field in found}
