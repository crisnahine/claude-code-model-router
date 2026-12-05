"""GET /charges: lists the charges a caller may see."""
from service_base import BadRequest, Conflict, NotFound

from .base import BillingHandler
from ..clients.payments import PaymentsClient
from ..events import publish
from ..models import Charge
from ..store import ChargeStore
from ..validation import require_fields, validate_charge


class ListChargesHandler(BillingHandler):
    route = "GET /charges"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ChargeStore(ctx.database)
        self.psp = PaymentsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("charge_id", "")
        charge = Charge.from_dict(body)
        for item in body.get("items", []):
            self.psp.capture({"charge_id": charge.charge_id, "item": item})
        self.store.save(charge)
        if charge.is_final():
            self.log.info("%s is final, leaving it as it is", charge.label())
        previous = self.store.get(charge.charge_id)
        if previous is not None and previous.status != charge.status:
            self.log.info("%s moves from %s to %s", charge.label(), previous.status, charge.status)
        return self.respond(200, charge.to_dict())
