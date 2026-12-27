"""Baskets, buying, and giving tickets back (docs/seats-and-sales.md)."""
from boxoffice import clock, customers, offers, orders, performances, seats
from boxoffice.db import transaction
from boxoffice.errors import Refused

HOLD_MINUTES = 10
RETURN_FEE = 200


def _can_be_held(seat, customer):
    """Whether this customer can put the seat in the basket."""
    if seat.status == seats.SOLD:
        return False
    return seat.status != seats.HELD or seat.held_by == customer.id or seat.held_until <= clock.now()


def hold(conn, customer, performance_id, names):
    """Puts seats in the customer's basket. All of them, or none."""
    with transaction(conn):
        performance = performances.load_before_start(conn, performance_id)
        wanted = seats.named(conn, performance.id, names)
        for seat in wanted:
            if not _can_be_held(seat, customer):
                raise Refused(f"seat {seat.name} is taken")
        until = clock.after(clock.now(), minutes=HOLD_MINUTES)
        seats.set_status(conn, wanted, seats.HELD, held_by=customer.id, held_until=until)
    return until


def buy(conn, customer, performance_id, names, payment_ref):
    """Turns seats in the customer's basket into an order."""
    with transaction(conn):
        performance = performances.load_before_start(conn, performance_id)
        wanted = seats.named(conn, performance.id, names)
        for seat in wanted:
            if seat.status != seats.HELD or seat.held_by != customer.id or seat.held_until <= clock.now():
                raise Refused(f"seat {seat.name} is no longer in the basket")
        return orders.create(conn, customer, performance, wanted, payment_ref)


def give_back(conn, customer, order_id, names):
    """Takes back tickets of an order. Returns the credit for them."""
    with transaction(conn):
        order = orders.load(conn, customer, order_id)
        performance = performances.load_before_start(conn, order.performance_id)
        returned = seats.named(conn, performance.id, names)
        tickets = {ticket.seat_id: ticket for ticket in order.tickets}
        for seat in returned:
            if seat.id not in tickets:
                raise Refused(f"the order has no ticket for {seat.name}")
        orders.take_back(conn, [tickets[seat.id] for seat in returned])
        credit = sum(max(tickets[seat.id].price - RETURN_FEE, 0) for seat in returned)
        customers.add_credit(conn, customer, credit)
        offers.hand_out(conn, performance, returned)
    return credit
