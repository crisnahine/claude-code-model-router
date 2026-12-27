"""The seats of each performance, with their price and state (docs/seats-and-sales.md)."""
from typing import NamedTuple, Optional

from boxoffice import clock
from boxoffice.errors import BadRequest, NotFound

FREE, HELD, OFFERED, SOLD = "free", "held", "offered", "sold"

_COLUMNS = "id, performance_id, row, number, price, status, held_by, held_until"


class Seat(NamedTuple):
    id: int
    performance_id: int
    row: str
    number: int
    price: int
    status: str
    held_by: Optional[int]
    held_until: Optional[str]

    @property
    def name(self):
        return f"{self.row}{self.number}"


def of_performance(conn, performance_id):
    """All seats, row by row."""
    rows = conn.execute(
        f"SELECT {_COLUMNS} FROM seats WHERE performance_id = ? ORDER BY row, number", (performance_id,)
    )
    return [Seat(*row) for row in rows]


def on_sale(conn, performance_id):
    """The seats that anybody can put in the basket now."""
    now = clock.now()
    return [
        seat
        for seat in of_performance(conn, performance_id)
        if seat.status == FREE or (seat.status == HELD and seat.held_until <= now)
    ]


def named(conn, performance_id, names):
    """The seats with these names, such as C14, in the order of the names."""
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names) or len(set(names)) != len(names) or not names:
        raise BadRequest("seats is a list of different seats, with one at least")
    known = {seat.name: seat for seat in of_performance(conn, performance_id)}
    for name in names:
        if name not in known:
            raise NotFound(f"there is no seat {name}")
    return [known[name] for name in names]


def set_status(conn, seats, status, held_by=None, held_until=None):
    """Puts the seats into a state. Has to be called inside a transaction."""
    conn.executemany(
        "UPDATE seats SET status = ?, held_by = ?, held_until = ? WHERE id = ?",
        [(status, held_by, held_until, seat.id) for seat in seats],
    )
