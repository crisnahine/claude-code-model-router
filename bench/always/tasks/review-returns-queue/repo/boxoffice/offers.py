"""Offers of returned tickets to the queue (docs/returns-queue.md, sections 3 and 4)."""
from typing import NamedTuple

from boxoffice import clock, customers, mail, money, orders, performances, seats, waiting
from boxoffice.db import transaction
from boxoffice.errors import NotFound, Refused

OPEN, TAKEN, DECLINED, RUN_OUT = "open", "taken", "declined", "run out"

OPEN_HOURS = 4
LAST_HOURS = 1  # before the start, when an offer ends at the latest
CLOSED_HOURS = 2  # before the start, when there are no new offers
AT_ONCE = 50


class Offer(NamedTuple):
    id: int
    entry_id: int
    total: int
    status: str
    expires_at: str


def load(conn, offer_id):
    row = conn.execute("SELECT id, entry_id, total, status, expires_at FROM offers WHERE id = ?", (offer_id,)).fetchone()
    if row is None:
        raise NotFound("no such offer")
    return Offer(*row)


def open_of(conn, entry):
    """The open offer of an entry, or None."""
    row = conn.execute("SELECT id FROM offers WHERE entry_id = ? AND status = ?", (entry.id, OPEN)).fetchone()
    return load(conn, row["id"]) if row else None


def seats_of(conn, offer, performance_id):
    ids = {row["seat_id"] for row in conn.execute("SELECT seat_id FROM offer_seats WHERE offer_id = ?", (offer.id,))}
    return [seat for seat in seats.of_performance(conn, performance_id) if seat.id in ids]


# Making offers


def side_by_side(left, party):
    """The first `party` seats next to each other in one row, or an empty list."""
    left = sorted(left, key=lambda seat: (seat.row, seat.number))
    for start in range(len(left) - party + 1):
        block = left[start:start + party]
        if all((seat.row, seat.number) == (block[0].row, block[0].number + n) for n, seat in enumerate(block)):
            return block
    return []


def hand_out(conn, performance, returned):
    """Offers seats that came back to the queue, and puts the others on sale. Has to be called inside a transaction."""
    left = list(returned)
    if clock.now() < clock.after(performance.starts_at, hours=-CLOSED_HOURS):
        for entry in waiting.in_order(conn, performance.id):
            block = side_by_side(left, entry.party)
            if block:
                _offer(conn, performance, entry, block)
                left = [seat for seat in left if seat not in block]
    seats.set_status(conn, left, seats.FREE)


def _offer(conn, performance, entry, block):
    now = clock.now()
    total = block[0].price * entry.party
    expires_at = min(clock.after(now, hours=OPEN_HOURS), clock.after(performance.starts_at, hours=-LAST_HOURS))
    offer_id = conn.execute(
        "INSERT INTO offers (entry_id, total, made_at, expires_at) VALUES (?, ?, ?, ?)", (entry.id, total, now, expires_at)
    ).lastrowid
    conn.executemany("INSERT INTO offer_seats (offer_id, seat_id) VALUES (?, ?)", [(offer_id, seat.id) for seat in block])
    seats.set_status(conn, block, seats.OFFERED)
    waiting.set_status(conn, entry, waiting.OFFERED)
    names = ", ".join(seat.name for seat in block)
    mail.queue(
        conn,
        customers.load(conn, entry.customer_id),
        f"Tickets for {performance.title}",
        f"We have {names} for you, for {money.text(total)}. They are yours until {clock.for_people(expires_at)}.",
    )


# How an offer ends


def _open_offer(conn, customer, offer_id):
    """An open offer of this customer, with its entry."""
    offer = load(conn, offer_id)
    entry = waiting.load(conn, offer.entry_id)
    if entry.customer_id != customer.id:
        raise NotFound("no such offer")
    if offer.status != OPEN:
        raise Refused("this offer isn't open any more")
    return offer, entry


def _close(conn, offer, status):
    conn.execute("UPDATE offers SET status = ? WHERE id = ?", (status, offer.id))


def take(conn, customer, offer_id, payment_ref):
    """Sells the seats of the offer to the customer."""
    with transaction(conn):
        offer, entry = _open_offer(conn, customer, offer_id)
        performance = performances.load(conn, entry.performance_id)
        order = orders.create(conn, customer, performance, seats_of(conn, offer, performance.id), payment_ref)
        _close(conn, offer, TAKEN)
        waiting.set_status(conn, entry, waiting.DONE)
        return order


def _decline(conn, offer, entry):
    _close(conn, offer, DECLINED)
    waiting.set_status(conn, entry, waiting.LEFT)
    performance = performances.load(conn, entry.performance_id)
    hand_out(conn, performance, seats_of(conn, offer, performance.id))


def decline(conn, customer, offer_id):
    with transaction(conn):
        _decline(conn, *_open_offer(conn, customer, offer_id))


def leave(conn, customer, entry_id):
    """The customer gives up the place in the queue."""
    with transaction(conn):
        entry = waiting.of_customer(conn, customer, entry_id)
        if entry.status not in (waiting.WAITING, waiting.OFFERED):
            raise Refused("this customer isn't in the queue")
        waiting.set_status(conn, entry, waiting.LEFT)


def run_out(conn):
    """Clears up after offers that nobody took in time."""
    late = conn.execute(
        "SELECT id FROM offers WHERE status = ? AND expires_at < ? ORDER BY expires_at, id LIMIT ?", (OPEN, clock.now(), AT_ONCE)
    ).fetchall()
    for row in late:
        with transaction(conn):
            _run_out(conn, row["id"])


def _run_out(conn, offer_id):
    offer = load(conn, offer_id)
    if offer.status != OPEN:  # it was taken or declined in the meantime
        return
    entry = waiting.load(conn, offer.entry_id)
    performance = performances.load(conn, entry.performance_id)
    _close(conn, offer, RUN_OUT)
    if entry.missed:
        waiting.set_status(conn, entry, waiting.LEFT)
        text = "It was the second one, so you have left the queue. You can join it again."
    else:
        waiting.to_the_back(conn, entry)
        text = "You are at the back of the queue now, and we keep looking."
    mail.queue(
        conn, customers.load(conn, entry.customer_id), f"Tickets for {performance.title}", f"Our offer has run out. {text}"
    )
    hand_out(conn, performance, seats_of(conn, offer, performance.id))
