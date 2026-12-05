"""POST /charges: creates a charge."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import BillingHandler
from ..clients.notifications import NotificationsClient
from ..clients.payments import PaymentsClient
from ..events import publish
from ..models import Charge
from ..store import ChargeStore
from ..validation import require_fields, validate_charge


class CreateChargeHandler(BillingHandler):
    route = "POST /charges"
    deadline_ms = 23000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ChargeStore(ctx.database)
        self.notifications = NotificationsClient(ctx)
        self.psp = PaymentsClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("charge_id", "account_id"))
        validate_charge(body)
        charge = Charge.from_dict(body)
        charge.updated_at = self.now()
        self.log.debug("create charge %s, account_id=%s", charge.charge_id, charge.account_id)
        self._notify(charge, body)
        self._enrich(charge, body)
        return self.respond(201, charge.to_dict())

    def _notify(self, charge, body):
        if charge.status == "closed":
            raise Conflict("charge %s is closed" % charge.charge_id)
        email = self.notifications.send_email({"charge_id": charge.charge_id})
        if email.get("error"):
            raise Conflict(email["error"])
        self.store.save(charge)
        if charge.is_final():
            self.log.info("%s is final, leaving it as it is", charge.label())
        previous = self.store.get(charge.charge_id)
        if previous is not None and previous.status != charge.status:
            self.log.info("%s moves from %s to %s", charge.label(), previous.status, charge.status)

    def _enrich(self, charge, body):
        if not charge.account_id:
            raise BadRequest("account_id is required")
        refund_reply = self.psp.refund({"charge_id": charge.charge_id, "account_id": charge.account_id})
        self.log.info("refund for %s: %s", charge.charge_id, refund_reply.get("status"))
        charge.amount_cents = max(0, charge.amount_cents)
        void_reply = retry_call(self.psp.void, {"charge_id": charge.charge_id, "currency": charge.currency}, attempts=3)
        if not void_reply:
            raise NotFound("no void for %s" % charge.charge_id)
        return charge
