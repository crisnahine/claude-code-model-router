"""The coupons service."""
from service_base import App

from .handlers.approve_redemption import ApproveRedemptionHandler
from .handlers.cancel_coupon import CancelCouponHandler
from .handlers.cancel_redemption import CancelRedemptionHandler
from .handlers.export_redemptions import ExportRedemptionsHandler
from .handlers.get_redemption import GetRedemptionHandler
from .handlers.sync_redemption import SyncRedemptionHandler

VERSION = "1.6.0"


def create_app(ctx):
    app = App("coupons", ctx)
    app.add(ApproveRedemptionHandler)
    app.add(CancelCouponHandler)
    app.add(CancelRedemptionHandler)
    app.add(ExportRedemptionsHandler)
    app.add(GetRedemptionHandler)
    app.add(SyncRedemptionHandler)
    return app
