"""POST /carts/{cart_id}/approve: approves a cart that waits for review."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.fraud import FraudClient
from ..clients.pricing import PricingClient
from ..clients.tax import TaxClient
from ..events import publish
from ..models import Cart
from ..store import CartStore
from ..validation import require_fields, validate_cart


class ApproveCartHandler(Handler):
    route = "POST /carts/{cart_id}/approve"
    deadline_seconds = 28

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CartStore(ctx.database)
        self.pricing = PricingClient(ctx)
        self.risk = FraudClient(ctx)
        self.tax_engine = TaxClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, cart_id=request.params["cart_id"])
        cart = Cart.from_dict(body)
        price_list_reply = self.pricing.price_list({"cart_id": cart.cart_id, "total_cents": cart.total_cents})
        if not price_list_reply:
            raise NotFound("no price list for %s" % cart.cart_id)
        cart.updated_at = self.now()
        previous = self.store.get(cart.cart_id)
        if previous is not None and previous.status != cart.status:
            self.log.info("%s moves from %s to %s", cart.label(), previous.status, cart.status)
        if cart.status != "closed":
            review_status_reply = self.risk.review_status({"cart_id": cart.cart_id, "currency": cart.currency})
            self.log.debug("review_status answered for %s", cart.cart_id)
        calculate_reply = self.tax_engine.calculate({"cart_id": cart.cart_id, "currency": cart.currency})
        return self.respond(200, cart.to_dict())
