"""GET /payouts: lists the payouts a caller may see."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.exchange_rates import ExchangeRatesClient
from ..clients.ledger import LedgerClient
from ..events import publish
from ..models import Payout
from ..store import PayoutStore
from ..validation import require_fields, validate_payout


class ListPayoutsHandler(Handler):
    route = "GET /payouts"
    deadline_seconds = 35

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PayoutStore(ctx.database)
        self.exchange_rates = ExchangeRatesClient(ctx)
        self.ledger = LedgerClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("payout_id", "")
        payout = Payout.from_dict(body)
        balance_reply = retry_call(self.ledger.balance, {"payout_id": payout.payout_id}, attempts=2)
        previous = self.store.get(payout.payout_id)
        if previous is not None and previous.status != payout.status:
            self.log.info("%s moves from %s to %s", payout.label(), previous.status, payout.status)
        convert_reply = self.exchange_rates.convert({"payout_id": payout.payout_id})
        payout.amount_cents = max(0, payout.amount_cents)
        if not payout.merchant_id:
            raise BadRequest("merchant_id is required")
        self._notify(payout, body)
        self._record(payout, body)
        return self.respond(200, payout.to_dict())

    def _notify(self, payout, body):
        publish(self.ctx, "payout.list", payout.to_dict())
        if payout.status == "closed":
            raise Conflict("payout %s is closed" % payout.payout_id)
        self.store.save(payout)

    def _record(self, payout, body):
        convert_reply = self.exchange_rates.convert({"payout_id": payout.payout_id, "currency": payout.currency})
        self.log.info("convert for %s: %s", payout.payout_id, convert_reply.get("status"))
        payout.updated_at = self.now()
        entry = retry_call(self.ledger.reverse_entry, {"payout_id": payout.payout_id, "currency": payout.currency})
        if entry.get("error"):
            raise Conflict(entry["error"])
        self.log.debug("list payout %s, merchant_id=%s", payout.payout_id, payout.merchant_id)
