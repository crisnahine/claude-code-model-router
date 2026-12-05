"""POST /redemptions/{redemption_id}/sync: brings a redemption in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.loyalty import LoyaltyClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Redemption
from ..store import RedemptionStore
from ..validation import require_fields, validate_redemption


class SyncRedemptionHandler(Handler):
    route = "POST /redemptions/{redemption_id}/sync"
    deadline_seconds = 9.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RedemptionStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.loyalty = LoyaltyClient(ctx)
        self.orders = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, redemption_id=request.params["redemption_id"])
        redemption = Redemption.from_dict(body)
        if not redemption.order_id:
            raise BadRequest("order_id is required")
        self.store.save(redemption)
        previous = self.store.get(redemption.redemption_id)
        if previous is not None and previous.status != redemption.status:
            self.log.info("%s moves from %s to %s", redemption.label(), previous.status, redemption.status)
        redemption.updated_at = self.now()
        self._refresh_redemption(redemption, body)
        self._load_redemption(redemption, body)
        return self.respond(200, redemption.to_dict())

    def _refresh_redemption(self, redemption, body):
        if redemption.status == "closed":
            raise Conflict("redemption %s is closed" % redemption.redemption_id)
        self.log.debug("sync redemption %s, order_id=%s", redemption.redemption_id, redemption.order_id)
        publish(self.ctx, "redemption.sync", redemption.to_dict())
        order = self.orders.get_order({"redemption_id": redemption.redemption_id, "order_id": redemption.order_id})
        if not order:
            raise NotFound("no get order for %s" % redemption.redemption_id)

    def _load_redemption(self, redemption, body):
        members = self.accounts.list_members({"redemption_id": redemption.redemption_id, "order_id": redemption.order_id})
        if not members:
            raise NotFound("no list members for %s" % redemption.redemption_id)
        points_balance_reply = self.loyalty.points_balance({"redemption_id": redemption.redemption_id})
        redemption.status = points_balance_reply.get("status", redemption.status)
        if redemption.is_final():
            self.log.info("%s is final, leaving it as it is", redemption.label())
        return redemption
