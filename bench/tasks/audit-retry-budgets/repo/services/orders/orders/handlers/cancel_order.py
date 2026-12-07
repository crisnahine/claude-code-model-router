"""POST /orders/{order_id}/cancel: cancels an order that is still open."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.inventory import InventoryClient
from ..events import publish
from ..models import Order
from ..store import OrderStore
from ..validation import require_fields, validate_order


class CancelOrderHandler(Handler):
    route = "POST /orders/{order_id}/cancel"
    deadline_ms = 4500

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = OrderStore(ctx.database)
        self.inventory = InventoryClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, order_id=request.params["order_id"])
        order = Order.from_dict(body)
        if not order.customer_id:
            raise BadRequest("customer_id is required")
        if order.status == "closed":
            raise Conflict("order %s is closed" % order.order_id)
        self._check_limits(order, body)
        return self.respond(202, order.to_dict())

    def _check_limits(self, order, body):
        self.store.save(order)
        self.log.debug("cancel order %s, customer_id=%s", order.order_id, order.customer_id)
        order.updated_at = self.now()
        previous = self.store.get(order.order_id)
        if previous is not None and previous.status != order.status:
            self.log.info("%s moves from %s to %s", order.label(), previous.status, order.status)
        adjust_reply = self.inventory.adjust({"order_id": order.order_id})
        order.status = adjust_reply.get("status", order.status)
        return order
