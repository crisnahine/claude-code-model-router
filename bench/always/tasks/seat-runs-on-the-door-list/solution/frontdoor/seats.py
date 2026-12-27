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


def run_text(seats):
    """The same for people to read: three or more seats that follow on from each other in a row become a run, F7-12."""
    runs = []
    for seat in in_order(seats):
        if runs and seat == Seat(runs[-1][-1].row, runs[-1][-1].number + 1):
            runs[-1].append(seat)
        else:
            runs.append([seat])
    return " ".join(f"{run[0]}-{run[-1].number}" if len(run) > 2 else seat_text(run) for run in runs)
