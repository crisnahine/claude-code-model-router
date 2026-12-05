"""The pricing service."""
from service_base import App

from .handlers.approve_rule import ApproveRuleHandler
from .handlers.create_rule import CreateRuleHandler
from .handlers.export_prices import ExportPricesHandler
from .handlers.get_price import GetPriceHandler
from .handlers.get_rule import GetRuleHandler

VERSION = "1.5.0"


def create_app(ctx):
    app = App("pricing", ctx)
    app.add(ApproveRuleHandler)
    app.add(CreateRuleHandler)
    app.add(ExportPricesHandler)
    app.add(GetPriceHandler)
    app.add(GetRuleHandler)
    return app
