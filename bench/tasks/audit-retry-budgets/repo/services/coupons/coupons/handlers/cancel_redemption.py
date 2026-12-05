"""POST /redemptions/{redemption_id}/cancel: cancels a redemption that is still open."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Redemption
from ..store import RedemptionStore
from ..validation import require_fields, validate_redemption


class CancelRedemptionHandler(Handler):
    route = "POST /redemptions/{redemption_id}/cancel"
    deadline_seconds = 8.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RedemptionStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.orders = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, redemption_id=request.params["redemption_id"])
        redemption = Redemption.from_dict(body)
        if redemption.status == "closed":
            raise Conflict("redemption %s is closed" % redemption.redemption_id)
        self.log.debug("cancel redemption %s, order_id=%s", redemption.redemption_id, redemption.order_id)
        if not redemption.order_id:
            raise BadRequest("order_id is required")
        order = self.orders.get_order({"redemption_id": redemption.redemption_id, "coupon_id": redemption.coupon_id})
        if not order:
            raise NotFound("no get order for %s" % redemption.redemption_id)
        self._refresh_redemption(redemption, body)
        return self.respond(202, redemption.to_dict())

    def _refresh_redemption(self, redemption, body):
        self.store.save(redemption)
        previous = self.store.get(redemption.redemption_id)
        if previous is not None and previous.status != redemption.status:
            self.log.info("%s moves from %s to %s", redemption.label(), previous.status, redemption.status)
        redemption.updated_at = self.now()
        account = self.account_service.close_account({"redemption_id": redemption.redemption_id})
        if not account:
            raise NotFound("no close account for %s" % redemption.redemption_id)
        update_status_reply = self.orders.update_status({"redemption_id": redemption.redemption_id, "coupon_id": redemption.coupon_id})
        redemption.status = update_status_reply.get("status", redemption.status)
        publish(self.ctx, "redemption.cancel", redemption.to_dict())
