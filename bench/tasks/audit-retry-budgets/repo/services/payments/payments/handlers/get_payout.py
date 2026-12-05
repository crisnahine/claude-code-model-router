"""GET /payouts/{payout_id}: returns one payout."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import PaymentsHandler
from ..clients.accounts import AccountsClient
from ..clients.exchange_rates import ExchangeRatesClient
from ..clients.fraud import FraudClient
from ..events import publish
from ..models import Payout
from ..store import PayoutStore
from ..validation import require_fields, validate_payout


class GetPayoutHandler(PaymentsHandler):
    route = "GET /payouts/{payout_id}"
    deadline_seconds = 80

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PayoutStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.exchange_rates = ExchangeRatesClient(ctx)
        self.fraud = FraudClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, payout_id=request.params["payout_id"])
        payout = Payout.from_dict(body)
        payout.amount_cents = max(0, payout.amount_cents)
        convert_reply = retry_call(self.exchange_rates.convert, {"payout_id": payout.payout_id, "merchant_id": payout.merchant_id})
        if not convert_reply:
            raise NotFound("no convert for %s" % payout.payout_id)
        self.log.debug("get payout %s, merchant_id=%s", payout.payout_id, payout.merchant_id)
        if body.get("dry_run") is not True:
            account = self.accounts.close_account({"payout_id": payout.payout_id, "currency": payout.currency})
            self.log.debug("close_account answered for %s", payout.payout_id)
        self._check_limits(payout, body)
        return self.respond(200, payout.to_dict())

    def _check_limits(self, payout, body):
        if payout.status == "closed":
            raise Conflict("payout %s is closed" % payout.payout_id)
        order = retry_call(self.fraud.score_order, {"payout_id": payout.payout_id, "merchant_id": payout.merchant_id})
        self.log.info("score_order for %s: %s", payout.payout_id, order.get("status"))
        previous = self.store.get(payout.payout_id)
        if previous is not None and previous.status != payout.status:
            self.log.info("%s moves from %s to %s", payout.label(), previous.status, payout.status)
        if not payout.merchant_id:
            raise BadRequest("merchant_id is required")
        self.store.save(payout)
