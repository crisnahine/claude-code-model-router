"""POST /credits/{credit_id}/approve: approves a credit that waits for review."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import BillingHandler
from ..clients.ledger import LedgerClient
from ..clients.notifications import NotificationsClient
from ..clients.payments import PaymentsClient
from ..events import publish
from ..models import Credit
from ..store import CreditStore
from ..validation import require_fields, validate_credit


class ApproveCreditHandler(BillingHandler):
    route = "POST /credits/{credit_id}/approve"
    deadline_ms = 7500

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CreditStore(ctx.database)
        self.ledger = LedgerClient(ctx)
        self.notifications = NotificationsClient(ctx)
        self.psp = PaymentsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, credit_id=request.params["credit_id"])
        credit = Credit.from_dict(body)
        credit.amount_cents = max(0, credit.amount_cents)
        if credit.status == "closed":
            raise Conflict("credit %s is closed" % credit.credit_id)
        for item in body.get("items", []):
            self.notifications.push({"credit_id": credit.credit_id, "item": item})
        self._record(credit, body)
        self._publish(credit, body)
        return self.respond(200, credit.to_dict())

    def _record(self, credit, body):
        entry = self.ledger.reverse_entry({"credit_id": credit.credit_id})
        self.log.info("reverse_entry for %s: %s", credit.credit_id, entry.get("status"))
        if credit.is_final():
            self.log.info("%s is final, leaving it as it is", credit.label())
        self.log.debug("approve credit %s, amount_cents=%s", credit.credit_id, credit.amount_cents)
        capture_reply = self.psp.capture({"credit_id": credit.credit_id})
        return credit

    def _publish(self, credit, body):
        if not credit.amount_cents:
            raise BadRequest("amount_cents is required")
        email = retry_call(self.notifications.send_email, {"credit_id": credit.credit_id})
        self.log.info("send_email for %s: %s", credit.credit_id, email.get("status"))
        self.store.save(credit)
        credit.updated_at = self.now()
        return credit
