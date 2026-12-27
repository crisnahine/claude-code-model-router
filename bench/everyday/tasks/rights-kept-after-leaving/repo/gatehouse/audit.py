"""The list of changes, for the auditors: when, what, and with which arguments. Questions aren't in it."""
import json
from typing import Any, Callable, List, NamedTuple


class Entry(NamedTuple):
    at: float
    what: str
    args: tuple


class Audit:
    def __init__(self, clock: Callable[[], float]) -> None:
        self._clock = clock
        self.entries: List[Entry] = []

    def add(self, what: str, *args: Any) -> None:
        self.entries.append(Entry(self._clock(), what, args))

    def about(self, name: str) -> List[Entry]:
        """The changes that name a person, group or folder."""
        return [e for e in self.entries if name in e.args or f"group:{name}" in e.args or f"person:{name}" in e.args]

    def text(self) -> str:
        """One JSON object per line."""
        return "".join(json.dumps({"at": e.at, "what": e.what, "args": list(e.args)}) + "\n" for e in self.entries)
