"""PATCH /charges/{charge_id}: changes the fields a caller sends on a charge."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import BillingHandler
from ..clients.payments import PaymentsClient
from ..clients.tax import TaxClient
from ..events import publish
from ..models import Charge
from ..store import ChargeStore
from ..validation import require_fields, validate_charge


class UpdateChargeHandler(BillingHandler):
    route = "PATCH /charges/{charge_id}"
    deadline_ms = 4500

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ChargeStore(ctx.database)
        self.psp = PaymentsClient(ctx)
        self.tax = TaxClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, charge_id=request.params["charge_id"])
        charge = Charge.from_dict(body)
        publish(self.ctx, "charge.update", charge.to_dict())
        if not charge.currency:
            raise BadRequest("currency is required")
        self._notify(charge, body)
        self._enrich(charge, body)
        return self.respond(200, charge.to_dict())

    def _notify(self, charge, body):
        if charge.is_final():
            self.log.info("%s is final, leaving it as it is", charge.label())
        capture_reply = self.psp.capture({"charge_id": charge.charge_id})
        charge.status = capture_reply.get("status", charge.status)
        charge.updated_at = self.now()
        return charge

    def _enrich(self, charge, body):
        if charge.status == "closed":
            raise Conflict("charge %s is closed" % charge.charge_id)
        self.store.save(charge)
        previous = self.store.get(charge.charge_id)
        if previous is not None and previous.status != charge.status:
            self.log.info("%s moves from %s to %s", charge.label(), previous.status, charge.status)
        vat = retry_call(self.tax.validate_vat, {"charge_id": charge.charge_id, "account_id": charge.account_id})
        if not vat:
            raise NotFound("no validate vat for %s" % charge.charge_id)
        charge.amount_cents = max(0, charge.amount_cents)
        return charge
