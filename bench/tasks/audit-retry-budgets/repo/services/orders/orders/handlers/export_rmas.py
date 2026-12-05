"""POST /rmas/export: exports rmas for a date range."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.shipping import ShippingClient
from ..events import publish
from ..models import Rma
from ..store import RmaStore
from ..validation import require_fields, validate_rma


class ExportRmasHandler(Handler):
    route = "POST /rmas/export"
    deadline_ms = 4500

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RmaStore(ctx.database)
        self.carrier_rates = ShippingClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("rma_id", "")
        rma = Rma.from_dict(body)
        publish(self.ctx, "rma.export", rma.to_dict())
        self.store.save(rma)
        if rma.status == "closed":
            raise Conflict("rma %s is closed" % rma.rma_id)
        label = self.carrier_rates.create_label({"rma_id": rma.rma_id})
        rma.status = label.get("status", rma.status)
        rates_reply = self.carrier_rates.rates({"rma_id": rma.rma_id, "reason": rma.reason})
        rma.status = rates_reply.get("status", rma.status)
        return self.respond(202, rma.to_dict())
