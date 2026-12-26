"""Plays a log of questions and changes against a service, with the clock of the log.

A log has one JSON object per line: {"at": moment, "do": method, "args": [...]}. `do` is a method of `Gatehouse`. For
"sync", the argument can also be the name of a file beside the log. Empty lines and lines that start with # are skipped.
"""
import json
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Tuple

from gatehouse.directory import Directory
from gatehouse.errors import GatehouseError
from gatehouse.service import Gatehouse

QUESTIONS = ("may", "role", "groups_of", "people_in", "who_may_open")
CHANGES = ("join", "leave", "create_group", "delete_group", "nest", "unnest", "grant", "revoke", "close", "suspend",
           "reinstate", "sync")


class LogClock:
    """Shows the moment of the line that is being played."""

    def __init__(self) -> None:
        self.now = 0

    def __call__(self) -> float:
        return self.now


def read(path: Path) -> List[Dict[str, Any]]:
    lines = []
    for text in Path(path).read_text(encoding="utf-8").splitlines():
        if text.strip() and not text.startswith("#"):
            line = json.loads(text)
            if line["do"] == "sync" and isinstance(line["args"][0], str):
                export = Path(path).parent / line["args"][0]
                line["args"] = [json.loads(export.read_text(encoding="utf-8"))]
            lines.append(line)
    return lines


def play(directory: Directory, lines: Iterable[Dict[str, Any]]) -> Iterator[Tuple[Dict[str, Any], Any]]:
    """(line, what the method returned) for each line. A refused change gives the error's text."""
    clock = LogClock()
    service = Gatehouse(directory, clock)
    for line in lines:
        if line["do"] not in QUESTIONS + CHANGES:
            raise GatehouseError(f"no such method: {line['do']!r}")
        clock.now = line["at"]
        try:
            yield line, getattr(service, line["do"])(*line["args"])
        except GatehouseError as error:
            yield line, f"refused: {error}"
