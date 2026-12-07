"""POST /redemptions/export: exports redemptions for a date range."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import CouponsHandler
from ..clients.accounts import AccountsClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Redemption
from ..store import RedemptionStore
from ..validation import require_fields, validate_redemption


class ExportRedemptionsHandler(CouponsHandler):
    route = "POST /redemptions/export"
    deadline_seconds = 15

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RedemptionStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.order_service = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("redemption_id", "")
        redemption = Redemption.from_dict(body)
        if redemption.status == "closed":
            raise Conflict("redemption %s is closed" % redemption.redemption_id)
        if not redemption.coupon_id:
            raise BadRequest("coupon_id is required")
        self._enrich(redemption, body)
        self._load_redemption(redemption, body)
        return self.respond(202, redemption.to_dict())

    def _enrich(self, redemption, body):
        publish(self.ctx, "redemption.export", redemption.to_dict())
        if redemption.is_final():
            self.log.info("%s is final, leaving it as it is", redemption.label())
        account = self.accounts.close_account({"redemption_id": redemption.redemption_id})

    def _load_redemption(self, redemption, body):
        update_status_reply = retry_call(self.order_service.update_status, {"redemption_id": redemption.redemption_id, "customer_id": redemption.customer_id}, pause_seconds=1)
        if not update_status_reply:
            raise NotFound("no update status for %s" % redemption.redemption_id)
        self.store.save(redemption)
        self.log.debug("export redemption %s, coupon_id=%s", redemption.redemption_id, redemption.coupon_id)
        account = self.accounts.get_account({"redemption_id": redemption.redemption_id, "coupon_id": redemption.coupon_id})
        if account.get("error"):
            raise Conflict(account["error"])
        return redemption
