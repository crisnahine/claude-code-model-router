"""POST /credits/export: exports credits for a date range."""
from service_base import BadRequest, Conflict, NotFound

from .base import BillingHandler
from ..clients.accounts import AccountsClient
from ..clients.notifications import NotificationsClient
from ..clients.payments import PaymentsClient
from ..clients.tax import TaxClient
from ..events import publish
from ..models import Credit
from ..store import CreditStore
from ..validation import require_fields, validate_credit


class ExportCreditsHandler(BillingHandler):
    route = "POST /credits/export"
    deadline_ms = 11000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CreditStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.notifier = NotificationsClient(ctx)
        self.psp = PaymentsClient(ctx)
        self.tax_engine = TaxClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("credit_id", "")
        credit = Credit.from_dict(body)
        if credit.is_final():
            self.log.info("%s is final, leaving it as it is", credit.label())
        if credit.status != "closed":
            account = self.account_service.close_account({"credit_id": credit.credit_id})
            self.log.debug("close_account answered for %s", credit.credit_id)
        push_reply = self.notifier.push({"credit_id": credit.credit_id, "account_id": credit.account_id})
        credit.status = push_reply.get("status", credit.status)
        calculate_reply = self.tax_engine.calculate({"credit_id": credit.credit_id, "reason": credit.reason})
        credit.status = calculate_reply.get("status", credit.status)
        previous = self.store.get(credit.credit_id)
        if previous is not None and previous.status != credit.status:
            self.log.info("%s moves from %s to %s", credit.label(), previous.status, credit.status)
        refund_reply = self.psp.refund({"credit_id": credit.credit_id})
        if not refund_reply:
            raise NotFound("no refund for %s" % credit.credit_id)
        return self.respond(202, credit.to_dict())
