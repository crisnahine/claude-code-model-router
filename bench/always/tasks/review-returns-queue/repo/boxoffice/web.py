"""What the web shop and the counter call: handle(conn, request) gives a status and a dict that is sent as JSON.

Whoever calls has signed the customer in and passes on the id."""
import re
from typing import NamedTuple, Optional

from boxoffice import customers, offers, performances, sales, seats, waiting
from boxoffice.errors import BadRequest, BoxOfficeError, NotFound


class Request(NamedTuple):
    method: str
    path: str
    customer_id: Optional[int] = None
    body: dict = {}


def _text(request, field):
    value = request.body.get(field)
    if not isinstance(value, str) or not value.strip():
        raise BadRequest(f"{field} is missing")
    return value.strip()


def seats_on_sale(conn, customer, request, performance_id):
    performance = performances.load(conn, performance_id)
    return 200, {"seats": [{"seat": s.name, "price": s.price} for s in seats.on_sale(conn, performance.id)]}


def hold(conn, customer, request, performance_id):
    return 200, {"held_until": sales.hold(conn, customer, performance_id, request.body.get("seats"))}


def buy(conn, customer, request, performance_id):
    order = sales.buy(conn, customer, performance_id, request.body.get("seats"), _text(request, "payment_ref"))
    return 201, {"order": order.id, "total": sum(ticket.price for ticket in order.tickets)}


def give_back(conn, customer, request, order_id):
    return 200, {"credit": sales.give_back(conn, customer, order_id, request.body.get("seats"))}


def _place(conn, entry):
    """What a customer sees of their place in the queue."""
    offer = offers.open_of(conn, entry)
    return {
        "entry": entry.id,
        "performance": entry.performance_id,
        "party": entry.party,
        "status": entry.status,
        "position": waiting.position(conn, entry),
        "offer": offer and {
            "offer": offer.id,
            "seats": [seat.name for seat in offers.seats_of(conn, offer, entry.performance_id)],
            "total": offer.total,
            "expires_at": offer.expires_at,
        },
    }


def join_queue(conn, customer, request, performance_id):
    return 201, _place(conn, waiting.join(conn, customer, performance_id, request.body.get("party")))


def see_place(conn, customer, request, entry_id):
    return 200, _place(conn, waiting.of_customer(conn, customer, entry_id))


def leave_queue(conn, customer, request, entry_id):
    offers.leave(conn, customer, entry_id)
    return 200, {}


def take_offer(conn, customer, request, offer_id):
    order = offers.take(conn, customer, offer_id, _text(request, "payment_ref"))
    return 201, {"order": order.id}


def decline_offer(conn, customer, request, offer_id):
    offers.decline(conn, customer, offer_id)
    return 200, {}


ROUTES = [
    ("GET", r"/performances/([0-9]+)/seats", seats_on_sale),
    ("POST", r"/performances/([0-9]+)/basket", hold),
    ("POST", r"/performances/([0-9]+)/orders", buy),
    ("POST", r"/performances/([0-9]+)/queue", join_queue),
    ("GET", r"/queue/([0-9]+)", see_place),
    ("DELETE", r"/queue/([0-9]+)", leave_queue),
    ("POST", r"/offers/([0-9]+)/take", take_offer),
    ("POST", r"/offers/([0-9]+)/decline", decline_offer),
    ("POST", r"/orders/([0-9]+)/returns", give_back),
]


def handle(conn, request):
    try:
        for method, pattern, view in ROUTES:
            match = re.fullmatch(pattern, request.path)
            if match and method == request.method:
                customer = customers.load(conn, request.customer_id)
                return view(conn, customer, request, int(match.group(1)))
        raise NotFound("no such page")
    except BoxOfficeError as error:
        return error.status, {"error": str(error)}
