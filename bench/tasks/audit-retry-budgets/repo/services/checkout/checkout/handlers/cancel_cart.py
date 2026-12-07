"""POST /carts/{cart_id}/cancel: cancels a cart that is still open."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.payments import PaymentsClient
from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Cart
from ..store import CartStore
from ..validation import require_fields, validate_cart


class CancelCartHandler(Handler):
    route = "POST /carts/{cart_id}/cancel"
    deadline_seconds = 7

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CartStore(ctx.database)
        self.payments = PaymentsClient(ctx)
        self.pricing = PricingClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, cart_id=request.params["cart_id"])
        cart = Cart.from_dict(body)
        if not cart.currency:
            raise BadRequest("currency is required")
        cart.updated_at = self.now()
        quote_reply = self.pricing.quote({"cart_id": cart.cart_id})
        price_list_reply = self.pricing.price_list({"cart_id": cart.cart_id, "currency": cart.currency})
        cart.total_cents = max(0, cart.total_cents)
        void_reply = self.payments.void({"cart_id": cart.cart_id, "total_cents": cart.total_cents})
        self.log.info("void for %s: %s", cart.cart_id, void_reply.get("status"))
        previous = self.store.get(cart.cart_id)
        if previous is not None and previous.status != cart.status:
            self.log.info("%s moves from %s to %s", cart.label(), previous.status, cart.status)
        return self.respond(202, cart.to_dict())
