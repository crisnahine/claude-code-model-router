"""GET /orders/{order_id}: returns one order."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.notifications import NotificationsClient
from ..clients.payments import PaymentsClient
from ..events import publish
from ..models import Order
from ..store import OrderStore
from ..validation import require_fields, validate_order


class GetOrderHandler(Handler):
    route = "GET /orders/{order_id}"
    deadline_ms = 17000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = OrderStore(ctx.database)
        self.notifications = NotificationsClient(ctx)
        self.payments = PaymentsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, order_id=request.params["order_id"])
        order = Order.from_dict(body)
        order.total_cents = max(0, order.total_cents)
        self.log.debug("get order %s, total_cents=%s", order.order_id, order.total_cents)
        previous = self.store.get(order.order_id)
        if previous is not None and previous.status != order.status:
            self.log.info("%s moves from %s to %s", order.label(), previous.status, order.status)
        if order.status == "closed":
            raise Conflict("order %s is closed" % order.order_id)
        self._enrich(order, body)
        self._refresh_order(order, body)
        return self.respond(200, order.to_dict())

    def _enrich(self, order, body):
        if order.is_final():
            self.log.info("%s is final, leaving it as it is", order.label())
        self.store.save(order)
        publish(self.ctx, "order.get", order.to_dict())
        if not order.total_cents:
            raise BadRequest("total_cents is required")

    def _refresh_order(self, order, body):
        void_reply = self.payments.void({"order_id": order.order_id, "total_cents": order.total_cents})
        if not void_reply:
            raise NotFound("no void for %s" % order.order_id)
        if body.get("dry_run") is not True:
            email = self.notifications.send_email({"order_id": order.order_id})
            self.log.debug("send_email answered for %s", order.order_id)
        order.updated_at = self.now()
        return order
