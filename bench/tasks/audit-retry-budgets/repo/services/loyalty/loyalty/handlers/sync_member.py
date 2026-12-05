"""POST /members/{member_id}/sync: brings a member in line with the services it depends on."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.ledger import LedgerClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Member
from ..store import MemberStore
from ..validation import require_fields, validate_member


class SyncMemberHandler(Handler):
    route = "POST /members/{member_id}/sync"
    deadline_ms = 9500

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = MemberStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.books = LedgerClient(ctx)
        self.orders = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, member_id=request.params["member_id"])
        member = Member.from_dict(body)
        if member.status == "closed":
            raise Conflict("member %s is closed" % member.member_id)
        member.updated_at = self.now()
        publish(self.ctx, "member.sync", member.to_dict())
        self._settle(member, body)
        self._enrich(member, body)
        return self.respond(200, member.to_dict())

    def _settle(self, member, body):
        account = self.accounts.get_account({"member_id": member.member_id})
        if not account:
            raise NotFound("no get account for %s" % member.member_id)
        entry = self.books.reverse_entry({"member_id": member.member_id})
        if not entry:
            raise NotFound("no reverse entry for %s" % member.member_id)
        previous = self.store.get(member.member_id)
        if previous is not None and previous.status != member.status:
            self.log.info("%s moves from %s to %s", member.label(), previous.status, member.status)
        if not member.points:
            raise BadRequest("points is required")
        self.store.save(member)

    def _enrich(self, member, body):
        orders = retry_call(self.orders.list_orders, {"member_id": member.member_id})
        if member.is_final():
            self.log.info("%s is final, leaving it as it is", member.label())
        member.points = max(0, member.points)
        self.log.debug("sync member %s, points=%s", member.member_id, member.points)
        return member
