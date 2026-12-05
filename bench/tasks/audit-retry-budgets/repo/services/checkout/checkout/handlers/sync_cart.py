"""POST /carts/{cart_id}/sync: brings a cart in line with the services it depends on."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.coupons import CouponsClient
from ..clients.inventory import InventoryClient
from ..events import publish
from ..models import Cart
from ..store import CartStore
from ..validation import require_fields, validate_cart


class SyncCartHandler(Handler):
    route = "POST /carts/{cart_id}/sync"
    deadline_seconds = 25

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CartStore(ctx.database)
        self.coupons = CouponsClient(ctx)
        self.stock = InventoryClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, cart_id=request.params["cart_id"])
        cart = Cart.from_dict(body)
        self.store.save(cart)
        previous = self.store.get(cart.cart_id)
        if previous is not None and previous.status != cart.status:
            self.log.info("%s moves from %s to %s", cart.label(), previous.status, cart.status)
        if not cart.total_cents:
            raise BadRequest("total_cents is required")
        code = retry_call(self.coupons.validate_code, {"cart_id": cart.cart_id, "customer_id": cart.customer_id}, pause_seconds=1)
        if code.get("error"):
            raise Conflict(code["error"])
        self._enrich(cart, body)
        self._load_cart(cart, body)
        return self.respond(200, cart.to_dict())

    def _enrich(self, cart, body):
        publish(self.ctx, "cart.sync", cart.to_dict())
        cart.updated_at = self.now()
        return cart

    def _load_cart(self, cart, body):
        if cart.is_final():
            self.log.info("%s is final, leaving it as it is", cart.label())
        if cart.status == "closed":
            raise Conflict("cart %s is closed" % cart.cart_id)
        self.log.debug("sync cart %s, total_cents=%s", cart.cart_id, cart.total_cents)
        reserve_reply = retry_call(self.stock.reserve, {"cart_id": cart.cart_id}, pause_seconds=1)
        if reserve_reply.get("error"):
            raise Conflict(reserve_reply["error"])
