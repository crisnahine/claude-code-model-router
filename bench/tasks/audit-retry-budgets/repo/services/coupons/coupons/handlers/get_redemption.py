"""GET /redemptions/{redemption_id}: returns one redemption."""
from service_base import BadRequest, Conflict, NotFound

from .base import CouponsHandler
from ..clients.accounts import AccountsClient
from ..clients.loyalty import LoyaltyClient
from ..events import publish
from ..models import Redemption
from ..store import RedemptionStore
from ..validation import require_fields, validate_redemption


class GetRedemptionHandler(CouponsHandler):
    route = "GET /redemptions/{redemption_id}"
    deadline_seconds = 9

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RedemptionStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.rewards = LoyaltyClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, redemption_id=request.params["redemption_id"])
        redemption = Redemption.from_dict(body)
        self.store.save(redemption)
        account = self.accounts.close_account({"redemption_id": redemption.redemption_id})
        if not account:
            raise NotFound("no close account for %s" % redemption.redemption_id)
        if redemption.is_final():
            self.log.info("%s is final, leaving it as it is", redemption.label())
        self._load_redemption(redemption, body)
        self._check_limits(redemption, body)
        return self.respond(200, redemption.to_dict())

    def _load_redemption(self, redemption, body):
        if not redemption.order_id:
            raise BadRequest("order_id is required")
        previous = self.store.get(redemption.redemption_id)
        if previous is not None and previous.status != redemption.status:
            self.log.info("%s moves from %s to %s", redemption.label(), previous.status, redemption.status)
        redemption.updated_at = self.now()

    def _check_limits(self, redemption, body):
        if redemption.status == "closed":
            raise Conflict("redemption %s is closed" % redemption.redemption_id)
        self.log.debug("get redemption %s, order_id=%s", redemption.redemption_id, redemption.order_id)
        points_balance_reply = self.rewards.points_balance({"redemption_id": redemption.redemption_id})
        if points_balance_reply.get("error"):
            raise Conflict(points_balance_reply["error"])
        return redemption
