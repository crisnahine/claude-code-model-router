"""POST /redemptions/{redemption_id}/approve: approves a redemption that waits for review."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..events import publish
from ..models import Redemption
from ..store import RedemptionStore
from ..validation import require_fields, validate_redemption


class ApproveRedemptionHandler(Handler):
    route = "POST /redemptions/{redemption_id}/approve"
    deadline_seconds = 6.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RedemptionStore(ctx.database)
        self.accounts = AccountsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, redemption_id=request.params["redemption_id"])
        redemption = Redemption.from_dict(body)
        if redemption.status == "closed":
            raise Conflict("redemption %s is closed" % redemption.redemption_id)
        members = self.accounts.list_members({"redemption_id": redemption.redemption_id, "order_id": redemption.order_id})
        if members.get("error"):
            raise Conflict(members["error"])
        redemption.updated_at = self.now()
        self._refresh_redemption(redemption, body)
        return self.respond(200, redemption.to_dict())

    def _refresh_redemption(self, redemption, body):
        self.log.debug("approve redemption %s, customer_id=%s", redemption.redemption_id, redemption.customer_id)
        self.store.save(redemption)
        publish(self.ctx, "redemption.approve", redemption.to_dict())
