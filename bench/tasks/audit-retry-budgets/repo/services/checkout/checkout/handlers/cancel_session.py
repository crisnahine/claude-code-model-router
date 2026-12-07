"""POST /sessions/{session_id}/cancel: cancels a session that is still open."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.fraud import FraudClient
from ..clients.inventory import InventoryClient
from ..events import publish
from ..models import Session
from ..store import SessionStore
from ..validation import require_fields, validate_session


class CancelSessionHandler(Handler):
    route = "POST /sessions/{session_id}/cancel"
    deadline_seconds = 12

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = SessionStore(ctx.database)
        self.fraud = FraudClient(ctx)
        self.inventory = InventoryClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, session_id=request.params["session_id"])
        session = Session.from_dict(body)
        if not session.customer_id:
            raise BadRequest("customer_id is required")
        review_status_reply = self.fraud.review_status({"session_id": session.session_id})
        session.status = review_status_reply.get("status", session.status)
        publish(self.ctx, "session.cancel", session.to_dict())
        level = self.inventory.stock_level({"session_id": session.session_id, "customer_id": session.customer_id})
        self.log.info("stock_level for %s: %s", session.session_id, level.get("status"))
        if session.is_final():
            self.log.info("%s is final, leaving it as it is", session.label())
        reserve_reply = self.inventory.reserve({"session_id": session.session_id, "customer_id": session.customer_id})
        session.status = reserve_reply.get("status", session.status)
        if session.status == "closed":
            raise Conflict("session %s is closed" % session.session_id)
        self._record(session, body)
        return self.respond(202, session.to_dict())

    def _record(self, session, body):
        session.step = max(0, session.step)
        self.store.save(session)
        self.log.debug("cancel session %s, customer_id=%s", session.session_id, session.customer_id)
        return session
