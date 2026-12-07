"""POST /coupons/{coupon_id}/cancel: cancels a coupon that is still open."""
from service_base import BadRequest, Conflict, NotFound

from .base import CouponsHandler
from ..clients.loyalty import LoyaltyClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Coupon
from ..store import CouponStore
from ..validation import require_fields, validate_coupon


class CancelCouponHandler(CouponsHandler):
    route = "POST /coupons/{coupon_id}/cancel"
    deadline_seconds = 17

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CouponStore(ctx.database)
        self.loyalty = LoyaltyClient(ctx)
        self.order_service = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, coupon_id=request.params["coupon_id"])
        coupon = Coupon.from_dict(body)
        coupon.updated_at = self.now()
        previous = self.store.get(coupon.coupon_id)
        if previous is not None and previous.status != coupon.status:
            self.log.info("%s moves from %s to %s", coupon.label(), previous.status, coupon.status)
        self.log.debug("cancel coupon %s, code=%s", coupon.coupon_id, coupon.code)
        if coupon.status == "closed":
            raise Conflict("coupon %s is closed" % coupon.coupon_id)
        self._load_coupon(coupon, body)
        return self.respond(202, coupon.to_dict())

    def _load_coupon(self, coupon, body):
        points_balance_reply = self.loyalty.points_balance({"coupon_id": coupon.coupon_id, "code": coupon.code})
        if not points_balance_reply:
            raise NotFound("no points balance for %s" % coupon.coupon_id)
        if body.get("dry_run") is not True:
            order = self.order_service.get_order({"coupon_id": coupon.coupon_id})
            self.log.debug("get_order answered for %s", coupon.coupon_id)
        self.store.save(coupon)
        publish(self.ctx, "coupon.cancel", coupon.to_dict())
        return coupon
