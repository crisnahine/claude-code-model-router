"""The hang lists of the shows."""
import json
from pathlib import Path
from typing import NamedTuple, Optional, Tuple

from flies.errors import DataError


class Piece(NamedTuple):
    id: str
    kind: str
    at: Optional[int]
    give: Optional[int]
    on: Optional[str]
    depth: int
    moves: bool
    made_of: dict  # what its weight comes from: the fields of a cloth, the weight of a built piece, or the lamps


class Show(NamedTuple):
    code: str
    title: str
    pieces: Tuple[Piece, ...]


def load(folder, code):
    """The show with this code."""
    path = Path(folder) / "shows" / f"{code}.json"
    if not path.is_file():
        raise DataError(f"there is no show {code}")
    data = json.loads(path.read_text(encoding="utf-8"))
    pieces = tuple(
        Piece(piece["id"], piece["kind"], piece.get("at_cm"), piece.get("give_cm"), piece.get("on"), piece["depth_cm"],
              piece.get("moves", False), piece)
        for piece in data["pieces"]
    )
    return Show(data["code"], data["title"], pieces)
