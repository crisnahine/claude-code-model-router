"""The orders service."""
from service_base import App

from .handlers.cancel_order import CancelOrderHandler
from .handlers.create_rma import CreateRmaHandler
from .handlers.export_rmas import ExportRmasHandler
from .handlers.get_order import GetOrderHandler
from .handlers.sync_order import SyncOrderHandler
from .handlers.update_rma import UpdateRmaHandler

VERSION = "1.6.0"


def create_app(ctx):
    app = App("orders", ctx)
    app.add(CancelOrderHandler)
    app.add(CreateRmaHandler)
    app.add(ExportRmasHandler)
    app.add(GetOrderHandler)
    app.add(SyncOrderHandler)
    app.add(UpdateRmaHandler)
    return app
