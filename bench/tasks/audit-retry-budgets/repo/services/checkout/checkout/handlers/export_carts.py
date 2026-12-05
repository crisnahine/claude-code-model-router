"""POST /carts/export: exports carts for a date range."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.fraud import FraudClient
from ..clients.payments import PaymentsClient
from ..events import publish
from ..models import Cart
from ..store import CartStore
from ..validation import require_fields, validate_cart


class ExportCartsHandler(Handler):
    route = "POST /carts/export"
    deadline_seconds = 8

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CartStore(ctx.database)
        self.fraud = FraudClient(ctx)
        self.psp = PaymentsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("cart_id", "")
        cart = Cart.from_dict(body)
        void_reply = self.psp.void({"cart_id": cart.cart_id, "total_cents": cart.total_cents})
        cart.status = void_reply.get("status", cart.status)
        if cart.is_final():
            self.log.info("%s is final, leaving it as it is", cart.label())
        self.store.save(cart)
        self.log.debug("export cart %s, currency=%s", cart.cart_id, cart.currency)
        self._load_cart(cart, body)
        return self.respond(202, cart.to_dict())

    def _load_cart(self, cart, body):
        if not cart.currency:
            raise BadRequest("currency is required")
        authorize_reply = self.psp.authorize({"cart_id": cart.cart_id})
        if authorize_reply.get("error"):
            raise Conflict(authorize_reply["error"])
        if body.get("dry_run") is not True:
            review_status_reply = self.fraud.review_status({"cart_id": cart.cart_id, "customer_id": cart.customer_id})
            self.log.debug("review_status answered for %s", cart.cart_id)
        publish(self.ctx, "cart.export", cart.to_dict())
        cart.total_cents = max(0, cart.total_cents)
