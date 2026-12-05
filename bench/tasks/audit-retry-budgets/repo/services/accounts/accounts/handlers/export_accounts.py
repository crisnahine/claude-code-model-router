"""POST /accounts/export: exports accounts for a date range."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.billing import BillingClient
from ..clients.documents import DocumentsClient
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Account
from ..store import AccountStore
from ..validation import require_fields, validate_account


class ExportAccountsHandler(Handler):
    route = "POST /accounts/export"
    deadline_seconds = 20

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AccountStore(ctx.database)
        self.billing_api = BillingClient(ctx)
        self.documents = DocumentsClient(ctx)
        self.notifier = NotificationsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("account_id", "")
        account = Account.from_dict(body)
        if account.is_final():
            self.log.info("%s is final, leaving it as it is", account.label())
        if account.status == "closed":
            raise Conflict("account %s is closed" % account.account_id)
        publish(self.ctx, "account.export", account.to_dict())
        get_balance_reply = self.billing_api.get_balance({"account_id": account.account_id, "country": account.country})
        account.status = get_balance_reply.get("status", account.status)
        self.log.debug("export account %s, country=%s", account.account_id, account.country)
        self._check_limits(account, body)
        self._record(account, body)
        return self.respond(202, account.to_dict())

    def _check_limits(self, account, body):
        previous = self.store.get(account.account_id)
        if previous is not None and previous.status != account.status:
            self.log.info("%s moves from %s to %s", account.label(), previous.status, account.status)
        push_reply = self.notifier.push({"account_id": account.account_id, "seats": account.seats})
        self.log.info("push for %s: %s", account.account_id, push_reply.get("status"))
        if not account.country:
            raise BadRequest("country is required")

    def _record(self, account, body):
        fetch_reply = self.documents.fetch({"account_id": account.account_id})
        account.status = fetch_reply.get("status", account.status)
        account.seats = max(0, account.seats)
        self.store.save(account)
        return account
