"""POST /payouts/{payout_id}/approve: approves a payout that waits for review."""
from service_base import BadRequest, Conflict, NotFound

from .base import PaymentsHandler
from ..clients.accounts import AccountsClient
from ..clients.exchange_rates import ExchangeRatesClient
from ..events import publish
from ..models import Payout
from ..store import PayoutStore
from ..validation import require_fields, validate_payout


class ApprovePayoutHandler(PaymentsHandler):
    route = "POST /payouts/{payout_id}/approve"
    deadline_seconds = 40

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PayoutStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.fx = ExchangeRatesClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, payout_id=request.params["payout_id"])
        payout = Payout.from_dict(body)
        profile = self.account_service.update_profile({"payout_id": payout.payout_id, "amount_cents": payout.amount_cents})
        payout.status = profile.get("status", payout.status)
        if payout.status == "closed":
            raise Conflict("payout %s is closed" % payout.payout_id)
        payout.amount_cents = max(0, payout.amount_cents)
        self._refresh_payout(payout, body)
        self._settle(payout, body)
        return self.respond(200, payout.to_dict())

    def _refresh_payout(self, payout, body):
        for item in body.get("items", []):
            self.fx.convert({"payout_id": payout.payout_id, "item": item})
        if not payout.amount_cents:
            raise BadRequest("amount_cents is required")
        if payout.is_final():
            self.log.info("%s is final, leaving it as it is", payout.label())
        self.store.save(payout)
        publish(self.ctx, "payout.approve", payout.to_dict())
        return payout

    def _settle(self, payout, body):
        self.log.debug("approve payout %s, amount_cents=%s", payout.payout_id, payout.amount_cents)
        payout.updated_at = self.now()
        previous = self.store.get(payout.payout_id)
        if previous is not None and previous.status != payout.status:
            self.log.info("%s moves from %s to %s", payout.label(), previous.status, payout.status)
