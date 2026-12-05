"""The checkout service."""
from service_base import App

from .handlers.approve_cart import ApproveCartHandler
from .handlers.cancel_cart import CancelCartHandler
from .handlers.cancel_session import CancelSessionHandler
from .handlers.export_carts import ExportCartsHandler
from .handlers.list_carts import ListCartsHandler
from .handlers.sync_cart import SyncCartHandler
from .handlers.update_cart import UpdateCartHandler

VERSION = "1.7.0"


def create_app(ctx):
    app = App("checkout", ctx)
    app.add(ApproveCartHandler)
    app.add(CancelCartHandler)
    app.add(CancelSessionHandler)
    app.add(ExportCartsHandler)
    app.add(ListCartsHandler)
    app.add(SyncCartHandler)
    app.add(UpdateCartHandler)
    return app
