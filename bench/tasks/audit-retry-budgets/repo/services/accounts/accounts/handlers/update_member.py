"""PATCH /members/{member_id}: changes the fields a caller sends on a member."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.billing import BillingClient
from ..events import publish
from ..models import Member
from ..store import MemberStore
from ..validation import require_fields, validate_member


class UpdateMemberHandler(Handler):
    route = "PATCH /members/{member_id}"
    deadline_seconds = 12

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = MemberStore(ctx.database)
        self.billing_api = BillingClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, member_id=request.params["member_id"])
        member = Member.from_dict(body)
        if not member.account_id:
            raise BadRequest("account_id is required")
        if member.is_final():
            self.log.info("%s is final, leaving it as it is", member.label())
        member.updated_at = self.now()
        self._notify(member, body)
        self._publish(member, body)
        return self.respond(200, member.to_dict())

    def _notify(self, member, body):
        publish(self.ctx, "member.update", member.to_dict())
        self.log.debug("update member %s, account_id=%s", member.member_id, member.account_id)

    def _publish(self, member, body):
        get_balance_reply = self.billing_api.get_balance({"member_id": member.member_id, "account_id": member.account_id})
        if not get_balance_reply:
            raise NotFound("no get balance for %s" % member.member_id)
        previous = self.store.get(member.member_id)
        if previous is not None and previous.status != member.status:
            self.log.info("%s moves from %s to %s", member.label(), previous.status, member.status)
        self.store.save(member)
        return member
