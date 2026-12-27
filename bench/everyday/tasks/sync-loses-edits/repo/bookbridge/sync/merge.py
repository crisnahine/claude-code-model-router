"""One entry out of two: what the desk has, what the phones have, and what both had after the last sync."""
from .. import fields


def merged(before, desk, rounds):
    """The fields that both books should hold. `before` is the fields after the last sync."""
    found = {}
    for field in fields.TEXTS:
        found[field] = _text(field, before, desk, rounds)
    for field in fields.LISTS:
        found[field] = _list(before[field], desk["fields"][field], rounds["fields"][field])
    return found


def _text(field, before, desk, rounds):
    ours, theirs = desk["fields"][field], rounds["fields"][field]
    if theirs in (ours, before[field]):
        return ours
    if ours == before[field]:
        return theirs
    return theirs if rounds["changed"][field] > desk["changed"][field] else ours


def _list(before, ours, theirs):
    if theirs in (ours, before):
        return ours
    if ours == before:
        return theirs
    return ours + [item for item in theirs if item not in ours]


def times_of(found, desk, rounds):
    """When each field was edited, taken from the book whose value it has."""
    return {field: (desk if found[field] == desk["fields"][field] else rounds)["changed"][field] for field in found}
