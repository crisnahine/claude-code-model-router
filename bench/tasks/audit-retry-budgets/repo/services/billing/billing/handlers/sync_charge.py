"""POST /charges/{charge_id}/sync: brings a charge in line with the services it depends on."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import BillingHandler
from ..clients.ledger import LedgerClient
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Charge
from ..store import ChargeStore
from ..validation import require_fields, validate_charge


class SyncChargeHandler(BillingHandler):
    route = "POST /charges/{charge_id}/sync"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ChargeStore(ctx.database)
        self.books = LedgerClient(ctx)
        self.notifications = NotificationsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, charge_id=request.params["charge_id"])
        charge = Charge.from_dict(body)
        if charge.status == "closed":
            raise Conflict("charge %s is closed" % charge.charge_id)
        balance_reply = retry_call(self.books.balance, {"charge_id": charge.charge_id, "account_id": charge.account_id}, attempts=2)
        self.log.info("balance for %s: %s", charge.charge_id, balance_reply.get("status"))
        publish(self.ctx, "charge.sync", charge.to_dict())
        self.log.debug("sync charge %s, account_id=%s", charge.charge_id, charge.account_id)
        charge.amount_cents = max(0, charge.amount_cents)
        self._enrich(charge, body)
        self._load_charge(charge, body)
        return self.respond(200, charge.to_dict())

    def _enrich(self, charge, body):
        push_reply = retry_call(self.notifications.push, {"charge_id": charge.charge_id})
        if push_reply.get("error"):
            raise Conflict(push_reply["error"])
        if charge.is_final():
            self.log.info("%s is final, leaving it as it is", charge.label())
        charge.updated_at = self.now()

    def _load_charge(self, charge, body):
        previous = self.store.get(charge.charge_id)
        if previous is not None and previous.status != charge.status:
            self.log.info("%s moves from %s to %s", charge.label(), previous.status, charge.status)
        if not charge.account_id:
            raise BadRequest("account_id is required")
        self.store.save(charge)
        return charge
