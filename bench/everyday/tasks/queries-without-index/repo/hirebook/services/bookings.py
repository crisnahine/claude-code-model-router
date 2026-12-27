"""Making, changing and ending a booking."""
from hirebook.queries import assets, audit, booking_lines, bookings, catalogue, customers, outbox, sites
from hirebook.services import pricing


class NotPossible(Exception):
    """Something the desk can explain to the customer. The text is shown as it is."""


def make(conn, user, fields, wanted):
    """wanted: a list of (model id, how many). Returns the id of the new booking."""
    customer = customers.get(conn, fields["customer_id"])
    if customer is None or customer["closed_at"]:
        raise NotPossible("This account is closed.")
    if customer["credit_hold"]:
        raise NotPossible("This account is on hold. Credit control can lift that.")
    site = sites.get(conn, fields["site_id"])
    if site is None or site["customer_id"] != customer["id"]:
        raise NotPossible("That site belongs to another customer.")
    days = pricing.days_of(fields["starts_on"], fields["ends_on"])

    booking_id = bookings.add(conn, created_by=user["user_id"], **fields)
    line_no = 0
    for model_id, count in wanted:
        rate = catalogue.rate_for(conn, model_id, days)
        if rate is None:
            raise NotPossible("There is no price for one of these machines yet.")
        for _ in range(count):
            line_no += 1
            booking_lines.add(conn, booking_id, line_no, model_id, rate)
    audit.add(conn, user["user_id"], "booking", booking_id, "made")
    return booking_id


def hand_out(conn, user, booking_id, asset_ids):
    """The machines leave the yard."""
    held = [a for a in asset_ids if booking_lines.who_has(conn, a)]
    if held:
        raise NotPossible(f"Still on another booking: {', '.join(map(str, held))}.")
    assets.set_status(conn, asset_ids, "out")
    bookings.set_status(conn, booking_id, "out")
    audit.add(conn, user["user_id"], "booking", booking_id, "handed out")


def take_back(conn, user, booking_id, line_nos, at):
    booking_lines.mark_returned(conn, booking_id, line_nos, at)
    lines = booking_lines.for_booking(conn, booking_id)
    back = [line["asset_id"] for line in lines if line["line_no"] in line_nos and line["asset_id"]]
    assets.set_status(conn, back, "in")
    if all(line["returned_at"] for line in lines):
        bookings.set_status(conn, booking_id, "returned")
    audit.add(conn, user["user_id"], "booking", booking_id, "took back")


def cancel(conn, user, booking_id):
    booking = bookings.get(conn, booking_id)
    if booking["status"] not in ("new", "confirmed"):
        raise NotPossible("Only a booking that hasn't started can be cancelled.")
    bookings.set_status(conn, booking_id, "cancelled")
    audit.add(conn, user["user_id"], "booking", booking_id, "cancelled")


def remind(conn, day):
    """A text to every customer whose hire starts on this day. Returns how many."""
    sent = 0
    for booking in bookings.starting_on(conn, day):
        customer = customers.get(conn, booking["customer_id"])
        if customer["phone"]:
            outbox.add(conn, "text", customer["phone"], f"Your hire {booking['reference']} starts on {day:%d %B}.")
            sent += 1
    return sent
