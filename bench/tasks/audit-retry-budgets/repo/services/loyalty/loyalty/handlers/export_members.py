"""POST /members/export: exports members for a date range."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.ledger import LedgerClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Member
from ..store import MemberStore
from ..validation import require_fields, validate_member


class ExportMembersHandler(Handler):
    route = "POST /members/export"
    deadline_ms = 10000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = MemberStore(ctx.database)
        self.ledger = LedgerClient(ctx)
        self.order_service = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("member_id", "")
        member = Member.from_dict(body)
        member.updated_at = self.now()
        self.log.debug("export member %s, tier=%s", member.member_id, member.tier)
        order = self.order_service.get_order({"member_id": member.member_id})
        if member.is_final():
            self.log.info("%s is final, leaving it as it is", member.label())
        self._notify(member, body)
        self._refresh_member(member, body)
        return self.respond(202, member.to_dict())

    def _notify(self, member, body):
        publish(self.ctx, "member.export", member.to_dict())
        previous = self.store.get(member.member_id)
        if previous is not None and previous.status != member.status:
            self.log.info("%s moves from %s to %s", member.label(), previous.status, member.status)

    def _refresh_member(self, member, body):
        self.store.save(member)
        if not member.tier:
            raise BadRequest("tier is required")
        if member.status != "closed":
            balance_reply = self.ledger.balance({"member_id": member.member_id, "customer_id": member.customer_id})
            self.log.debug("balance answered for %s", member.member_id)
        if member.status == "closed":
            raise Conflict("member %s is closed" % member.member_id)
