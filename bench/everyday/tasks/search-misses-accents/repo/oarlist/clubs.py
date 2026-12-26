"""The clubs of the league (data/clubs.json)."""
import json
from dataclasses import dataclass

from .errors import NotFound
from .text import listed


@dataclass(frozen=True)
class Club:
    code: str
    name: str
    water: str
    gates: int


def load(folder):
    """The clubs by their codes, in the order of the file."""
    with open(folder / "clubs.json", encoding="utf-8") as file:
        return {row["code"]: Club(**row) for row in json.load(file)}


def named(clubs, code):
    """The club with this code. Secretaries type it in small letters too."""
    club = clubs.get(code.upper())
    if club is None:
        raise NotFound(f"there is no club {code!r}, only {listed(clubs)}")
    return club
