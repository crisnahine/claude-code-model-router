"""POST /logins: creates a login."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.mail_relay import MailRelayClient
from ..events import publish
from ..models import Login
from ..store import LoginStore
from ..validation import require_fields, validate_login


class CreateLoginHandler(Handler):
    route = "POST /logins"
    deadline_ms = 19000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = LoginStore(ctx.database)
        self.mailer = MailRelayClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("login_id", "user_id"))
        validate_login(body)
        login = Login.from_dict(body)
        previous = self.store.get(login.login_id)
        if previous is not None and previous.status != login.status:
            self.log.info("%s moves from %s to %s", login.label(), previous.status, login.status)
        self.log.debug("create login %s, user_id=%s", login.login_id, login.user_id)
        self._record(login, body)
        self._enrich(login, body)
        return self.respond(201, login.to_dict())

    def _record(self, login, body):
        if not login.user_id:
            raise BadRequest("user_id is required")
        if login.status == "closed":
            raise Conflict("login %s is closed" % login.login_id)

    def _enrich(self, login, body):
        self.store.save(login)
        login.updated_at = self.now()
        if login.is_final():
            self.log.info("%s is final, leaving it as it is", login.label())
        bounce_status_reply = self.mailer.bounce_status({"login_id": login.login_id, "ip": login.ip})
        if not bounce_status_reply:
            raise NotFound("no bounce status for %s" % login.login_id)
        return login
