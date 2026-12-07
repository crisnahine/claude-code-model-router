"""POST /accounts/{account_id}/cancel: cancels an account that is still open."""
from service_base import BadRequest, Conflict, NotFound

from .base import AccountsHandler
from ..clients.identity import IdentityClient
from ..events import publish
from ..models import Account
from ..store import AccountStore
from ..validation import require_fields, validate_account


class CancelAccountHandler(AccountsHandler):
    route = "POST /accounts/{account_id}/cancel"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AccountStore(ctx.database)
        self.identity = IdentityClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, account_id=request.params["account_id"])
        account = Account.from_dict(body)
        if not account.seats:
            raise BadRequest("seats is required")
        account.updated_at = self.now()
        publish(self.ctx, "account.cancel", account.to_dict())
        session = self.identity.issue_session({"account_id": account.account_id, "email": account.email})
        account.status = session.get("status", account.status)
        token = self.identity.verify_token({"account_id": account.account_id})
        self.log.info("verify_token for %s: %s", account.account_id, token.get("status"))
        account.seats = max(0, account.seats)
        user = self.identity.lookup_user({"account_id": account.account_id, "email": account.email})
        account.status = user.get("status", account.status)
        return self.respond(202, account.to_dict())
