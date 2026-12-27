"""What is due for its test."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Due:
    part: str
    kind: str
    lift: str
    since_test: int
    left: int  # below zero when it is over
    failed: str = None


def due(book, state, within):
    """The parts on a lift that failed, or have at most `within` minutes left, in the order of the list."""
    found = []
    for name, part in state.parts.items():
        if part["lift"] is None:
            continue
        kind = book.parts[name]["kind"]
        left = book.kinds[kind]["test_after_hours"] * 60 - part["since_test"]
        if part["failed"] or left <= within:
            found.append(Due(name, kind, part["lift"], part["since_test"], left, part["failed"]))
    return sorted(found, key=lambda one: (0, 0, one.part) if one.failed else (1, one.left, one.part))
