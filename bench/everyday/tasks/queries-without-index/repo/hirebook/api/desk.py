"""The page of a depot's desk: calendar, search, bookings."""
import datetime

from hirebook.queries import audit, bookings, customers, deliveries, inspections, payments, sites
from hirebook.services import bookings as service

MAX_DAYS = 62


def calendar(conn, user, first, last):
    if (last - first).days > MAX_DAYS:
        return 400, {"error": f"Ask for {MAX_DAYS} days at most."}
    return 200, {"bookings": bookings.calendar(conn, user["depot_id"], first, last)}


def search(conn, user, text):
    """An account number, one of our references, an order number, or a name."""
    text = text.strip()
    if len(text) < 3:
        return 400, {"error": "Type three letters or more."}
    if text.isdigit() and len(text) == 4:
        return 200, {"bookings": bookings.by_last_digits(conn, text)}
    if text[0].upper() == "K" and text[1:].isdigit():
        return 200, {"customers": customers.by_account_no(conn, text)}
    found = bookings.look_up(conn, text)
    if found:
        return 200, {"bookings": found}
    return 200, {"customers": customers.search(conn, text) or customers.search_all_fields(conn, text)}


def customer_card(conn, user, customer_id):
    customer = customers.get(conn, customer_id)
    if customer is None:
        return 404, {"error": "No such customer."}
    return 200, {"customer": customer, "contacts": customers.contacts(conn, customer_id),
                 "sites": sites.for_customer(conn, customer_id), "bookings": bookings.for_customer(conn, customer_id)}


def booking_card(conn, user, booking_id):
    booking = bookings.get(conn, booking_id)
    if booking is None:
        return 404, {"error": "No such booking."}
    return 200, {"booking": booking, "deliveries": deliveries.for_booking(conn, booking_id),
                 "history": audit.history(conn, "booking", booking_id)}


def make_booking(conn, user, body):
    fields = {k: body.get(k) for k in ("reference", "customer_id", "site_id", "starts_on", "ends_on",
                                       "customer_order_no")}
    fields.update(depot_id=user["depot_id"], source="desk")
    if fields["starts_on"] < datetime.date.today():
        return 400, {"error": "A hire can't start in the past."}
    try:
        return 201, {"id": service.make(conn, user, fields, body["machines"])}
    except service.NotPossible as why:
        return 409, {"error": str(why)}


def open_payments(conn, user):
    return 200, {"payments": payments.not_matched(conn)}


def safety(conn, user, since):
    return 200, {"failed": inspections.failed_since(conn, since)}
