"""Orders and their tickets."""
from typing import NamedTuple, Tuple

from boxoffice import clock, seats
from boxoffice.errors import NotFound


class Ticket(NamedTuple):
    id: int
    seat_id: int
    price: int


class Order(NamedTuple):
    id: int
    customer_id: int
    performance_id: int
    tickets: Tuple[Ticket, ...]  # those that weren't given back


def create(conn, customer, performance, bought, payment_ref):
    """Sells the seats at their price. Has to be called inside a transaction."""
    order_id = conn.execute(
        "INSERT INTO orders (customer_id, performance_id, payment_ref, created_at) VALUES (?, ?, ?, ?)",
        (customer.id, performance.id, payment_ref, clock.now()),
    ).lastrowid
    conn.executemany(
        "INSERT INTO tickets (order_id, seat_id, price) VALUES (?, ?, ?)",
        [(order_id, seat.id, seat.price) for seat in bought],
    )
    seats.set_status(conn, bought, seats.SOLD)
    return load(conn, customer, order_id)


def load(conn, customer, order_id):
    """An order of this customer."""
    row = conn.execute(
        "SELECT id, customer_id, performance_id FROM orders WHERE id = ? AND customer_id = ?", (order_id, customer.id)
    ).fetchone()
    if row is None:
        raise NotFound("no such order")
    tickets = conn.execute(
        "SELECT id, seat_id, price FROM tickets WHERE order_id = ? AND returned_at IS NULL ORDER BY id", (order_id,)
    )
    return Order(*row, tuple(Ticket(*ticket) for ticket in tickets))


def take_back(conn, tickets):
    """Marks the tickets as given back. Has to be called inside a transaction."""
    now = clock.now()
    conn.executemany("UPDATE tickets SET returned_at = ? WHERE id = ?", [(now, ticket.id) for ticket in tickets])
