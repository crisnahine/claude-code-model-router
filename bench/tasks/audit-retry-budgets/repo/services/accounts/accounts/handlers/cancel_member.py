"""POST /members/{member_id}/cancel: cancels a member that is still open."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.billing import BillingClient
from ..events import publish
from ..models import Member
from ..store import MemberStore
from ..validation import require_fields, validate_member


class CancelMemberHandler(Handler):
    route = "POST /members/{member_id}/cancel"
    deadline_seconds = 21.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = MemberStore(ctx.database)
        self.billing_api = BillingClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, member_id=request.params["member_id"])
        member = Member.from_dict(body)
        if member.is_final():
            self.log.info("%s is final, leaving it as it is", member.label())
        if not member.email:
            raise BadRequest("email is required")
        if member.status == "closed":
            raise Conflict("member %s is closed" % member.member_id)
        self._refresh_member(member, body)
        self._enrich(member, body)
        return self.respond(202, member.to_dict())

    def _refresh_member(self, member, body):
        publish(self.ctx, "member.cancel", member.to_dict())
        self.log.debug("cancel member %s, email=%s", member.member_id, member.email)
        charge = self.billing_api.create_charge({"member_id": member.member_id})
        member.status = charge.get("status", member.status)
        return member

    def _enrich(self, member, body):
        member.updated_at = self.now()
        previous = self.store.get(member.member_id)
        if previous is not None and previous.status != member.status:
            self.log.info("%s moves from %s to %s", member.label(), previous.status, member.status)
        return member
