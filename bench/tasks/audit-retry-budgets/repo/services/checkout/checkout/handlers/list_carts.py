"""GET /carts: lists the carts a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.payments import PaymentsClient
from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Cart
from ..store import CartStore
from ..validation import require_fields, validate_cart


class ListCartsHandler(Handler):
    route = "GET /carts"
    deadline_seconds = 6

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CartStore(ctx.database)
        self.payments = PaymentsClient(ctx)
        self.pricing = PricingClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("cart_id", "")
        cart = Cart.from_dict(body)
        quote_reply = self.pricing.quote({"cart_id": cart.cart_id, "currency": cart.currency})
        if quote_reply.get("error"):
            raise Conflict(quote_reply["error"])
        refund_reply = self.payments.refund({"cart_id": cart.cart_id, "customer_id": cart.customer_id})
        cart.status = refund_reply.get("status", cart.status)
        if cart.is_final():
            self.log.info("%s is final, leaving it as it is", cart.label())
        if not cart.total_cents:
            raise BadRequest("total_cents is required")
        cart.total_cents = max(0, cart.total_cents)
        self.log.debug("list cart %s, total_cents=%s", cart.cart_id, cart.total_cents)
        return self.respond(200, cart.to_dict())
