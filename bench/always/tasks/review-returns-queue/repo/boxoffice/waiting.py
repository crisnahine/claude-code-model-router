"""The queue for returned tickets: who waits for which performance (docs/returns-queue.md, sections 1 and 2)."""
from typing import NamedTuple

from boxoffice import clock, performances
from boxoffice.db import transaction
from boxoffice.errors import BadRequest, NotFound, Refused

MOST_SEATS = 6
WAITING, OFFERED, DONE, LEFT = "waiting", "offered", "done", "left"

_COLUMNS = "id, performance_id, customer_id, party, queued_at, status, missed"


class Entry(NamedTuple):
    id: int
    performance_id: int
    customer_id: int
    party: int
    queued_at: str
    status: str
    missed: int


def load(conn, entry_id):
    row = conn.execute(f"SELECT {_COLUMNS} FROM queue_entries WHERE id = ?", (entry_id,)).fetchone()
    if row is None:
        raise NotFound("no such place in the queue")
    return Entry(*row)


def of_customer(conn, customer, entry_id):
    """An entry of this customer."""
    entry = load(conn, entry_id)
    if entry.customer_id != customer.id:
        raise NotFound("no such place in the queue")
    return entry


def join(conn, customer, performance_id, party):
    """Puts the customer at the back of the queue."""
    if type(party) is not int or not 1 <= party <= MOST_SEATS:
        raise BadRequest(f"a party has 1 to {MOST_SEATS} people")
    with transaction(conn):
        performance = performances.load_before_start(conn, performance_id)
        if conn.execute(
            "SELECT 1 FROM queue_entries WHERE performance_id = ? AND customer_id = ? AND status IN (?, ?)",
            (performance.id, customer.id, WAITING, OFFERED),
        ).fetchone():
            raise Refused("this customer is in the queue")
        entry_id = conn.execute(
            "INSERT INTO queue_entries (performance_id, customer_id, party, queued_at) VALUES (?, ?, ?, ?)",
            (performance.id, customer.id, party, clock.now()),
        ).lastrowid
    return load(conn, entry_id)


def in_order(conn, performance_id):
    """The entries that wait for an offer, from the front to the back."""
    rows = conn.execute(
        f"SELECT {_COLUMNS} FROM queue_entries WHERE performance_id = ? AND status = ? ORDER BY id",
        (performance_id, WAITING),
    )
    return [Entry(*row) for row in rows.fetchall()]


def position(conn, entry):
    """1 for the front of the queue, or None for an entry that isn't waiting."""
    if entry.status != WAITING:
        return None
    ahead = conn.execute(
        "SELECT COUNT(*) FROM queue_entries WHERE performance_id = ? AND status = ?"
        " AND (queued_at < ? OR (queued_at = ? AND id < ?))",
        (entry.performance_id, WAITING, entry.queued_at, entry.queued_at, entry.id),
    ).fetchone()[0]
    return ahead + 1


def set_status(conn, entry, status):
    """Has to be called inside a transaction, like to_the_back."""
    conn.execute("UPDATE queue_entries SET status = ? WHERE id = ?", (status, entry.id))


def to_the_back(conn, entry):
    """The entry waits again, behind all others."""
    conn.execute(
        "UPDATE queue_entries SET status = ?, queued_at = ?, missed = missed + 1 WHERE id = ?",
        (WAITING, clock.now(), entry.id),
    )
