"""Seats: a row of one or two letters and a number, such as F7 or AA12."""
import re
from typing import NamedTuple

_SEAT = re.compile(r"([A-Z]{1,2})([1-9][0-9]*)")


class Seat(NamedTuple):
    row: str
    number: int

    def __str__(self):
        return f"{self.row}{self.number}"


def parse(text):
    """The seat that `text` names. ValueError when it names none."""
    match = _SEAT.fullmatch(text.strip().upper())
    if not match:
        raise ValueError(f"not a seat: {text!r}")
    return Seat(match.group(1), int(match.group(2)))


def in_order(seats):
    """The seats from the front to the back, and from the lowest number up."""
    return sorted(seats, key=lambda seat: (len(seat.row), seat.row, seat.number))


def seat_text(seats):
    """The seats in their order, with a space between two of them."""
    return " ".join(str(seat) for seat in in_order(seats))
