"""Which seats and cabins of a sailing can be picked."""
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Set

from flagkit import flags

from services.common.context import RequestContext

ROW_LETTERS = "ABCDEFGHJK"  # no I: it reads like a 1 on the ticket


@dataclass
class Deck:
    name: str
    rows: int
    seats_per_row: int
    step_free_rows: Set[int] = field(default_factory=set)
    closed: Set[str] = field(default_factory=set)

    def seats(self) -> List[str]:
        return [f"{row}{ROW_LETTERS[i]}" for row in range(1, self.rows + 1) for i in range(self.seats_per_row)]


def free_seats(deck: Deck, taken: Set[str]) -> List[str]:
    return [seat for seat in deck.seats() if seat not in taken and seat not in deck.closed]


def seat_plan(ctx: RequestContext, decks: Sequence[Deck], taken: Dict[str, Set[str]]) -> dict:
    """What the shop needs to draw the seats: the new map has one entry for each seat, the old one a count per deck."""
    if flags.is_on("booking.seat-map-v2", fallback=True, **ctx.flag_args()):
        return {
            "kind": "map",
            "decks": [
                {
                    "name": deck.name,
                    "rows": deck.rows,
                    "across": deck.seats_per_row,
                    "seats": [
                        {
                            "id": seat,
                            "free": seat not in taken.get(deck.name, set()) and seat not in deck.closed,
                            "step_free": int(seat[:-1]) in deck.step_free_rows,
                        }
                        for seat in deck.seats()
                    ],
                }
                for deck in decks
            ],
        }
    return {
        "kind": "counts",
        "decks": [{"name": deck.name, "free": len(free_seats(deck, taken.get(deck.name, set())))} for deck in decks],
    }


def seats_together(deck: Deck, taken: Set[str], party: int) -> List[str]:
    """The first run of `party` free seats in one row, or an empty list."""
    free = set(free_seats(deck, taken))
    for row in range(1, deck.rows + 1):
        run: List[str] = []
        for i in range(deck.seats_per_row):
            seat = f"{row}{ROW_LETTERS[i]}"
            run = run + [seat] if seat in free else []
            if len(run) == party:
                return run
    return []
