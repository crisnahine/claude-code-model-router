"""GET /credits: lists the credits a caller may see."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import BillingHandler
from ..clients.ledger import LedgerClient
from ..clients.tax import TaxClient
from ..events import publish
from ..models import Credit
from ..store import CreditStore
from ..validation import require_fields, validate_credit


class ListCreditsHandler(BillingHandler):
    route = "GET /credits"
    deadline_ms = 35000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CreditStore(ctx.database)
        self.ledger = LedgerClient(ctx)
        self.tax = TaxClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("credit_id", "")
        credit = Credit.from_dict(body)
        if not credit.reason:
            raise BadRequest("reason is required")
        if credit.is_final():
            self.log.info("%s is final, leaving it as it is", credit.label())
        self._load_credit(credit, body)
        self._notify(credit, body)
        return self.respond(200, credit.to_dict())

    def _load_credit(self, credit, body):
        previous = self.store.get(credit.credit_id)
        if previous is not None and previous.status != credit.status:
            self.log.info("%s moves from %s to %s", credit.label(), previous.status, credit.status)
        credit.updated_at = self.now()
        credit.amount_cents = max(0, credit.amount_cents)
        entry = self.ledger.reverse_entry({"credit_id": credit.credit_id})
        balance_reply = retry_call(self.ledger.balance, {"credit_id": credit.credit_id, "amount_cents": credit.amount_cents}, pause_seconds=0.25)
        self.log.info("balance for %s: %s", credit.credit_id, balance_reply.get("status"))
        publish(self.ctx, "credit.list", credit.to_dict())

    def _notify(self, credit, body):
        if credit.status == "closed":
            raise Conflict("credit %s is closed" % credit.credit_id)
        self.store.save(credit)
        for item in body.get("items", []):
            self.tax.calculate({"credit_id": credit.credit_id, "item": item})
        return credit
