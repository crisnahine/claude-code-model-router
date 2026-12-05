"""GET /tokens: lists the tokens a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.mail_relay import MailRelayClient
from ..clients.sms_gateway import SmsGatewayClient
from ..events import publish
from ..models import Token
from ..store import TokenStore
from ..validation import require_fields, validate_token


class ListTokensHandler(Handler):
    route = "GET /tokens"
    deadline_ms = 19000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = TokenStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.mailer = MailRelayClient(ctx)
        self.sms_gateway = SmsGatewayClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("token_id", "")
        token = Token.from_dict(body)
        account = self.accounts.get_account({"token_id": token.token_id, "expires_at": token.expires_at})
        self.log.info("get_account for %s: %s", token.token_id, account.get("status"))
        self.log.debug("list token %s, scope=%s", token.token_id, token.scope)
        if token.status == "closed":
            raise Conflict("token %s is closed" % token.token_id)
        if token.is_final():
            self.log.info("%s is final, leaving it as it is", token.label())
        deliver_reply = self.mailer.deliver({"token_id": token.token_id, "user_id": token.user_id})
        report = self.sms_gateway.delivery_report({"token_id": token.token_id, "user_id": token.user_id})
        if report.get("error"):
            raise Conflict(report["error"])
        return self.respond(200, token.to_dict())
