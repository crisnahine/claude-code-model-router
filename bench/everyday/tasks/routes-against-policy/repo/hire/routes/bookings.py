"""Bookings, from the reservation to the return."""
import datetime as dt
from decimal import Decimal

from hire.access import only, permission, requires
from hire.domain import calendar, pricing
from hire.domain.money import text
from hire.http import BadRequest, Conflict, NotFound, Response
from hire.routing import Group

group = Group("/v1/bookings", default=permission("bookings.read"))


def load(request, booking_id, *states):
    booking = request.store.bookings.get(booking_id)
    if booking is None:
        raise NotFound("no such booking")
    if states and booking["status"] not in states:
        raise Conflict(f"the booking is {booking['status']}")
    return booking


def price(request, item, start, end):
    return pricing.quote(item, start, end, request.settings, request.store.discounts.find())


@group.get()
def list_bookings(request):
    """Filters: customer_id, status, depot_id. The first page holds 100 bookings; `after` is the last id of the page before."""
    query = request.query
    customer_id = query.get("customer_id") or request.caller.customer_id
    found = request.store.bookings.find(**({"customer_id": customer_id} if customer_id else {}))
    if query.get("status"):
        found = [b for b in found if b["status"] == query["status"]]
    if query.get("depot_id"):
        items = {i["id"] for i in request.store.equipment.find(depot_id=query["depot_id"])}
        found = [b for b in found if b["item_id"] in items]
    if query.get("after"):
        found = [b for b in found if b["id"] > query["after"]]
    return Response({"bookings": found[:100], "more": len(found) > 100})


@group.post()
@requires("bookings.create")
def create_booking(request):
    caller = request.caller
    customer_id = caller.customer_id if caller.role == "customer" else request.field("customer_id")
    if request.store.customers.get(customer_id) is None:
        raise BadRequest("no such customer", field="customer_id")
    item = request.store.equipment.get(request.field("item_id"))
    if item is None or item["state"] == "retired":
        raise BadRequest("no such item", field="item_id")
    start, end = calendar.period(request.field("start"), request.field("end"), request.store.today(),
                                 request.settings.max_hire_days)
    calendar.ensure_free(request.store.bookings.find(), item["id"], start, end)
    quote = price(request, item, start, end)
    booking = request.store.bookings.add(customer_id=customer_id, item_id=item["id"], start=start.isoformat(),
                                         end=end.isoformat(), status="reserved", total=quote["total"],
                                         discount=quote["discount"])
    request.store.note(request, "booking.create", booking["id"])
    return Response({**booking, "quote": quote}, 201)


@group.get("/{booking_id}")
def show_booking(request, booking_id):
    booking = load(request, booking_id)
    request.caller.must_own(booking["customer_id"])
    return Response({**booking, "item": request.store.equipment.get(booking["item_id"])})


@requires("bookings.change")
@group.patch("/{booking_id}")
def change_booking(request, booking_id):
    """Moves a reservation to other days or to another item. The price is worked out again."""
    booking = load(request, booking_id, "reserved")
    item = request.store.equipment.get(request.field("item_id", required=False, default=booking["item_id"]))
    if item is None or item["state"] == "retired":
        raise BadRequest("no such item", field="item_id")
    start, end = calendar.period(request.field("start", required=False, default=booking["start"]),
                                 request.field("end", required=False, default=booking["end"]),
                                 request.store.today(), request.settings.max_hire_days)
    calendar.ensure_free(request.store.bookings.find(), item["id"], start, end, but=booking_id)
    quote = price(request, item, start, end)
    booking.update(item_id=item["id"], start=start.isoformat(), end=end.isoformat(), total=quote["total"],
                   discount=quote["discount"])
    request.store.note(request, "booking.change", booking_id)
    return Response(booking)


@group.post("/{booking_id}/cancel")
@requires("bookings.cancel")
def cancel_booking(request, booking_id):
    booking = load(request, booking_id, "reserved")
    request.caller.must_own(booking["customer_id"])
    notice = (dt.date.fromisoformat(booking["start"]) - request.store.today()).days
    booking.update(status="cancelled", total=booking["total"] if notice < 1 else "0.00")
    request.store.note(request, "booking.cancel", booking_id)
    return Response(booking)


@group.post("/{booking_id}/extend")
def extend_booking(request, booking_id):
    """Moves the last day of a hire. The days that are added cost the usual rate."""
    request.caller.need("bookings.extend")
    booking = load(request, booking_id, "reserved", "out")
    request.caller.must_own(booking["customer_id"])
    start, old_end = dt.date.fromisoformat(booking["start"]), dt.date.fromisoformat(booking["end"])
    end = calendar.parse_day(request.field("end"), "end")
    if end <= old_end:
        raise BadRequest("the new last day must be later than the old one", field="end")
    if pricing.days_of(start, end) > request.settings.max_hire_days:
        raise BadRequest(f"a hire lasts {request.settings.max_hire_days} days at most", field="end")
    calendar.ensure_free(request.store.bookings.find(), booking["item_id"], old_end + dt.timedelta(days=1), end,
                         but=booking_id)
    quote = price(request, request.store.equipment.get(booking["item_id"]), start, end)
    booking.update(end=end.isoformat(), total=quote["total"])
    request.store.note(request, "booking.extend", booking_id)
    return Response(booking)


@group.post("/{booking_id}/checkout")
@only("staff")
def hand_out(request, booking_id):
    booking = load(request, booking_id, "reserved")
    item = request.store.equipment.get(booking["item_id"])
    if item["state"] != "ready":
        raise Conflict(f"the item is {item['state']}")
    if not request.store.documents.find(customer_id=booking["customer_id"]):
        raise Conflict("the customer has shown no identity document yet")
    booking["status"] = "out"
    item["state"] = "out"
    request.store.note(request, "booking.checkout", booking_id)
    return Response({**booking, "deposit": price(request, item, dt.date.fromisoformat(booking["start"]),
                                                 dt.date.fromisoformat(booking["end"]))["deposit"]})


@group.post("/{booking_id}/return")
@requires("bookings.return")
def take_back(request, booking_id):
    booking = load(request, booking_id, "out")
    item = request.store.equipment.get(booking["item_id"])
    fee = pricing.late_fee(dt.date.fromisoformat(booking["end"]), request.store.today(), request.settings)
    booking.update(status="returned", total=text(Decimal(booking["total"]) + Decimal(fee)))
    item["state"] = "repair" if request.field("damaged", bool, required=False, default=False) else "ready"
    request.store.note(request, "booking.return", booking_id)
    return Response({**booking, "late_fee": fee})
