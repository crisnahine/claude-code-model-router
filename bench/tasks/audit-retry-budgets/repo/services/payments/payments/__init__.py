"""The payments service."""
from service_base import App

from .handlers.approve_payment import ApprovePaymentHandler
from .handlers.approve_payout import ApprovePayoutHandler
from .handlers.create_payment import CreatePaymentHandler
from .handlers.get_payout import GetPayoutHandler
from .handlers.list_payouts import ListPayoutsHandler

VERSION = "1.5.0"


def create_app(ctx):
    app = App("payments", ctx)
    app.add(ApprovePaymentHandler)
    app.add(ApprovePayoutHandler)
    app.add(CreatePaymentHandler)
    app.add(GetPayoutHandler)
    app.add(ListPayoutsHandler)
    return app
