"""POST /rmas: creates a rma."""
from service_base import BadRequest, Conflict, NotFound

from .base import OrdersHandler
from ..clients.payments import PaymentsClient
from ..clients.pricing import PricingClient
from ..clients.shipping import ShippingClient
from ..events import publish
from ..models import Rma
from ..store import RmaStore
from ..validation import require_fields, validate_rma


class CreateRmaHandler(OrdersHandler):
    route = "POST /rmas"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RmaStore(ctx.database)
        self.pricing = PricingClient(ctx)
        self.psp = PaymentsClient(ctx)
        self.shipping = ShippingClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("rma_id", "order_id"))
        validate_rma(body)
        rma = Rma.from_dict(body)
        self.log.debug("create rma %s, items=%s", rma.rma_id, rma.items)
        price_list_reply = self.pricing.price_list({"rma_id": rma.rma_id})
        rma.status = price_list_reply.get("status", rma.status)
        if rma.status == "closed":
            raise Conflict("rma %s is closed" % rma.rma_id)
        authorize_reply = self.psp.authorize({"rma_id": rma.rma_id})
        self.log.info("authorize for %s: %s", rma.rma_id, authorize_reply.get("status"))
        if body.get("dry_run") is not True:
            rates_reply = self.shipping.rates({"rma_id": rma.rma_id})
            self.log.debug("rates answered for %s", rma.rma_id)
        if rma.is_final():
            self.log.info("%s is final, leaving it as it is", rma.label())
        return self.respond(201, rma.to_dict())
