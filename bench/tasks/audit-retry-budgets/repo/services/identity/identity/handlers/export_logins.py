"""POST /logins/export: exports logins for a date range."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.mail_relay import MailRelayClient
from ..events import publish
from ..models import Login
from ..store import LoginStore
from ..validation import require_fields, validate_login


class ExportLoginsHandler(Handler):
    route = "POST /logins/export"
    deadline_ms = 36000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = LoginStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.mail_relay = MailRelayClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("login_id", "")
        login = Login.from_dict(body)
        account = self.accounts.close_account({"login_id": login.login_id})
        login.status = account.get("status", login.status)
        previous = self.store.get(login.login_id)
        if previous is not None and previous.status != login.status:
            self.log.info("%s moves from %s to %s", login.label(), previous.status, login.status)
        deliver_reply = retry_call(self.mail_relay.deliver, {"login_id": login.login_id}, attempts=3)
        if not deliver_reply:
            raise NotFound("no deliver for %s" % login.login_id)
        self.store.save(login)
        if login.status == "closed":
            raise Conflict("login %s is closed" % login.login_id)
        publish(self.ctx, "login.export", login.to_dict())
        return self.respond(202, login.to_dict())
