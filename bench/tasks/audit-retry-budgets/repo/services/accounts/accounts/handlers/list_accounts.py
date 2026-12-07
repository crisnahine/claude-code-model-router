"""GET /accounts: lists the accounts a caller may see."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import AccountsHandler
from ..clients.billing import BillingClient
from ..clients.identity import IdentityClient
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Account
from ..store import AccountStore
from ..validation import require_fields, validate_account


class ListAccountsHandler(AccountsHandler):
    route = "GET /accounts"
    deadline_seconds = 75

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AccountStore(ctx.database)
        self.billing_api = BillingClient(ctx)
        self.identity = IdentityClient(ctx)
        self.notifier = NotificationsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("account_id", "")
        account = Account.from_dict(body)
        account.seats = max(0, account.seats)
        if not account.country:
            raise BadRequest("country is required")
        credit = retry_call(self.billing_api.apply_credit, {"account_id": account.account_id}, attempts=3)
        if not credit:
            raise NotFound("no apply credit for %s" % account.account_id)
        if account.status != "closed":
            get_balance_reply = self.billing_api.get_balance({"account_id": account.account_id, "country": account.country})
            self.log.debug("get_balance answered for %s", account.account_id)
        self._enrich(account, body)
        return self.respond(200, account.to_dict())

    def _enrich(self, account, body):
        self.store.save(account)
        previous = self.store.get(account.account_id)
        if previous is not None and previous.status != account.status:
            self.log.info("%s moves from %s to %s", account.label(), previous.status, account.status)
        token = self.identity.verify_token({"account_id": account.account_id, "country": account.country})
        if account.is_final():
            self.log.info("%s is final, leaving it as it is", account.label())
        self.log.debug("list account %s, country=%s", account.account_id, account.country)
        push_reply = self.notifier.push({"account_id": account.account_id})
