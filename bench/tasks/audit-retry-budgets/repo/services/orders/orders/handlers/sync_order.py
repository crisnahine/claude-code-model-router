"""POST /orders/{order_id}/sync: brings an order in line with the services it depends on."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import OrdersHandler
from ..clients.inventory import InventoryClient
from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Order
from ..store import OrderStore
from ..validation import require_fields, validate_order


class SyncOrderHandler(OrdersHandler):
    route = "POST /orders/{order_id}/sync"
    deadline_ms = 18000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = OrderStore(ctx.database)
        self.inventory = InventoryClient(ctx)
        self.prices = PricingClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, order_id=request.params["order_id"])
        order = Order.from_dict(body)
        self.store.save(order)
        previous = self.store.get(order.order_id)
        if previous is not None and previous.status != order.status:
            self.log.info("%s moves from %s to %s", order.label(), previous.status, order.status)
        self._check_limits(order, body)
        self._record(order, body)
        return self.respond(200, order.to_dict())

    def _check_limits(self, order, body):
        if order.status == "closed":
            raise Conflict("order %s is closed" % order.order_id)
        order.updated_at = self.now()
        self.log.debug("sync order %s, customer_id=%s", order.order_id, order.customer_id)
        order.total_cents = max(0, order.total_cents)
        quote_reply = retry_call(self.prices.quote, {"order_id": order.order_id, "currency": order.currency})
        if quote_reply.get("error"):
            raise Conflict(quote_reply["error"])
        for item in body.get("items", []):
            self.inventory.adjust({"order_id": order.order_id, "item": item})
        return order

    def _record(self, order, body):
        if order.is_final():
            self.log.info("%s is final, leaving it as it is", order.label())
        if order.status != "closed":
            level = self.inventory.stock_level({"order_id": order.order_id, "customer_id": order.customer_id})
            self.log.debug("stock_level answered for %s", order.order_id)
        publish(self.ctx, "order.sync", order.to_dict())
        return order
