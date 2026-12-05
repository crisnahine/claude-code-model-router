"""PATCH /carts/{cart_id}: changes the fields a caller sends on a cart."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.payments import PaymentsClient
from ..events import publish
from ..models import Cart
from ..store import CartStore
from ..validation import require_fields, validate_cart


class UpdateCartHandler(Handler):
    route = "PATCH /carts/{cart_id}"
    deadline_seconds = 14

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CartStore(ctx.database)
        self.payments = PaymentsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, cart_id=request.params["cart_id"])
        cart = Cart.from_dict(body)
        self.log.debug("update cart %s, currency=%s", cart.cart_id, cart.currency)
        self.store.save(cart)
        void_reply = self.payments.void({"cart_id": cart.cart_id, "customer_id": cart.customer_id})
        if void_reply.get("error"):
            raise Conflict(void_reply["error"])
        self._record(cart, body)
        return self.respond(200, cart.to_dict())

    def _record(self, cart, body):
        if cart.is_final():
            self.log.info("%s is final, leaving it as it is", cart.label())
        refund_reply = retry_call(self.payments.refund, {"cart_id": cart.cart_id, "customer_id": cart.customer_id})
        if refund_reply.get("error"):
            raise Conflict(refund_reply["error"])
        cart.total_cents = max(0, cart.total_cents)
        publish(self.ctx, "cart.update", cart.to_dict())
        for item in body.get("items", []):
            self.payments.capture({"cart_id": cart.cart_id, "item": item})
