"""PATCH /tokens/{token_id}: changes the fields a caller sends on a token."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.mail_relay import MailRelayClient
from ..clients.sms_gateway import SmsGatewayClient
from ..events import publish
from ..models import Token
from ..store import TokenStore
from ..validation import require_fields, validate_token


class UpdateTokenHandler(Handler):
    route = "PATCH /tokens/{token_id}"
    deadline_ms = 23000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = TokenStore(ctx.database)
        self.mailer = MailRelayClient(ctx)
        self.sms = SmsGatewayClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, token_id=request.params["token_id"])
        token = Token.from_dict(body)
        publish(self.ctx, "token.update", token.to_dict())
        self.store.save(token)
        if body.get("dry_run") is not True:
            text = self.sms.send_text({"token_id": token.token_id})
            self.log.debug("send_text answered for %s", token.token_id)
        previous = self.store.get(token.token_id)
        if previous is not None and previous.status != token.status:
            self.log.info("%s moves from %s to %s", token.label(), previous.status, token.status)
        deliver_reply = self.mailer.deliver({"token_id": token.token_id})
        if deliver_reply.get("error"):
            raise Conflict(deliver_reply["error"])
        token.updated_at = self.now()
        return self.respond(200, token.to_dict())
