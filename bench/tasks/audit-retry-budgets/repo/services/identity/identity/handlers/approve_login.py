"""POST /logins/{login_id}/approve: approves a login that waits for review."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.sms_gateway import SmsGatewayClient
from ..events import publish
from ..models import Login
from ..store import LoginStore
from ..validation import require_fields, validate_login


class ApproveLoginHandler(Handler):
    route = "POST /logins/{login_id}/approve"
    deadline_ms = 23000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = LoginStore(ctx.database)
        self.sms_gateway = SmsGatewayClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, login_id=request.params["login_id"])
        login = Login.from_dict(body)
        if login.status == "closed":
            raise Conflict("login %s is closed" % login.login_id)
        login.updated_at = self.now()
        self.store.save(login)
        self._check_limits(login, body)
        self._notify(login, body)
        return self.respond(200, login.to_dict())

    def _check_limits(self, login, body):
        self.log.debug("approve login %s, method=%s", login.login_id, login.method)
        if not login.method:
            raise BadRequest("method is required")
        publish(self.ctx, "login.approve", login.to_dict())
        if login.is_final():
            self.log.info("%s is final, leaving it as it is", login.label())

    def _notify(self, login, body):
        text = self.sms_gateway.send_text({"login_id": login.login_id})
        self.log.info("send_text for %s: %s", login.login_id, text.get("status"))
        previous = self.store.get(login.login_id)
        if previous is not None and previous.status != login.status:
            self.log.info("%s moves from %s to %s", login.label(), previous.status, login.status)
