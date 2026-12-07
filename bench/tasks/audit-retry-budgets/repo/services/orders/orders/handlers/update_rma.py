"""PATCH /rmas/{rma_id}: changes the fields a caller sends on a rma."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.payments import PaymentsClient
from ..clients.shipping import ShippingClient
from ..events import publish
from ..models import Rma
from ..store import RmaStore
from ..validation import require_fields, validate_rma


class UpdateRmaHandler(Handler):
    route = "PATCH /rmas/{rma_id}"
    deadline_ms = 4000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RmaStore(ctx.database)
        self.carrier_rates = ShippingClient(ctx)
        self.payments = PaymentsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, rma_id=request.params["rma_id"])
        rma = Rma.from_dict(body)
        publish(self.ctx, "rma.update", rma.to_dict())
        void_reply = self.payments.void({"rma_id": rma.rma_id})
        if not void_reply:
            raise NotFound("no void for %s" % rma.rma_id)
        previous = self.store.get(rma.rma_id)
        if previous is not None and previous.status != rma.status:
            self.log.info("%s moves from %s to %s", rma.label(), previous.status, rma.status)
        authorize_reply = self.payments.authorize({"rma_id": rma.rma_id, "reason": rma.reason})
        if not authorize_reply:
            raise NotFound("no authorize for %s" % rma.rma_id)
        self._notify(rma, body)
        self._settle(rma, body)
        return self.respond(200, rma.to_dict())

    def _notify(self, rma, body):
        if not rma.reason:
            raise BadRequest("reason is required")
        rma.items = max(0, rma.items)
        self.log.debug("update rma %s, reason=%s", rma.rma_id, rma.reason)
        if rma.status == "closed":
            raise Conflict("rma %s is closed" % rma.rma_id)

    def _settle(self, rma, body):
        for item in body.get("items", []):
            self.carrier_rates.create_label({"rma_id": rma.rma_id, "item": item})
        if rma.is_final():
            self.log.info("%s is final, leaving it as it is", rma.label())
        rma.updated_at = self.now()
        self.store.save(rma)
        return rma
