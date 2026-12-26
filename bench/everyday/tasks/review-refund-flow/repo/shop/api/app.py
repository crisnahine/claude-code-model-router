"""The routes, and what is the same for every request."""
import logging
import re

from shop.api import auth, catalog, orders, refunds
from shop.api.http import Response
from shop.errors import ShopError

log = logging.getLogger(__name__)

OPEN, SIGNED_IN = "open", "signed in"

ROUTES = [
    ("GET", r"/products", OPEN, catalog.search_products),
    ("GET", r"/products/([A-Z0-9-]+)", OPEN, catalog.get_product),
    ("GET", r"/orders", SIGNED_IN, orders.list_orders),
    ("GET", r"/orders/([0-9]+)", SIGNED_IN, orders.get_order),
    ("POST", r"/orders/([0-9]+)/cancel", SIGNED_IN, orders.cancel_order),
    ("POST", r"/orders/([0-9]+)/delivered", SIGNED_IN, orders.mark_delivered),
    ("POST", r"/orders/([0-9]+)/refunds", SIGNED_IN, refunds.create_refund),
    ("GET", r"/orders/([0-9]+)/refunds", SIGNED_IN, refunds.list_refunds),
    ("GET", r"/refunds/([0-9]+)", SIGNED_IN, refunds.get_refund),
    ("POST", r"/refunds/([0-9]+)/approve", SIGNED_IN, refunds.approve_refund),
    ("POST", r"/refunds/([0-9]+)/reject", SIGNED_IN, refunds.reject_refund),
    ("POST", r"/webhooks/paywick", OPEN, refunds.paywick_event),
]


class App:
    def __init__(self, conn, gateway):
        self.conn, self.gateway = conn, gateway

    def handle(self, request):
        """Answers a request. `request.caller` is set here, from its token."""
        known_path = False
        for method, pattern, access, handler in ROUTES:
            match = re.fullmatch(pattern, request.path)
            if match is None:
                continue
            known_path = True
            if method == request.method:
                return self._answer(request, access, handler, match.groups())
        return Response(405 if known_path else 404, {"error": "no such address"})

    def _answer(self, request, access, handler, args):
        caller = auth.caller_of(self.conn, request.headers.get("authorization"))
        if access == SIGNED_IN and caller is None:
            return Response(401, {"error": "sign in first"})
        object.__setattr__(request, "caller", caller)
        try:
            return handler(self, request, *args)
        except ShopError as error:
            return Response(error.status, {"error": str(error)})
        except Exception:
            log.exception("%s %s", request.method, request.path)
            return Response(500, {"error": "something went wrong"})
