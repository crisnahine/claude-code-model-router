"""The rooms of our houses."""
import dataclasses

from alderwick.errors import NotFound


@dataclasses.dataclass(frozen=True)
class Room:
    id: int
    house: str
    name: str
    seats: int
    half_credits: int


_COLUMNS = "id, house, name, seats, half_credits"


def add(conn, house, name, seats, half_credits):
    done = conn.execute(
        "INSERT INTO rooms (house, name, seats, half_credits) VALUES (?, ?, ?, ?)", (house, name, seats, half_credits)
    )
    return done.lastrowid


def load(conn, room_id):
    """A room that can be booked."""
    row = conn.execute(f"SELECT {_COLUMNS} FROM rooms WHERE id = ? AND in_use = 1", (room_id,)).fetchone()
    if row is None:
        raise NotFound(f"no room {room_id}")
    return Room(*row)


def every(conn):
    rows = conn.execute(f"SELECT {_COLUMNS} FROM rooms WHERE in_use = 1 ORDER BY house, name")
    return [Room(*row) for row in rows]


def big_enough(conn, seats):
    """Rooms with at least so many seats, the smallest first."""
    found = [room for room in every(conn) if room.seats >= seats]
    return sorted(found, key=lambda room: (room.seats, room.house, room.name))
