"""The inventory service."""
from service_base import App

from .handlers.approve_stock import ApproveStockHandler
from .handlers.cancel_transfer import CancelTransferHandler
from .handlers.export_transfers import ExportTransfersHandler
from .handlers.list_transfers import ListTransfersHandler
from .handlers.sync_stock import SyncStockHandler
from .handlers.update_stock import UpdateStockHandler

VERSION = "1.6.0"


def create_app(ctx):
    app = App("inventory", ctx)
    app.add(ApproveStockHandler)
    app.add(CancelTransferHandler)
    app.add(ExportTransfersHandler)
    app.add(ListTransfersHandler)
    app.add(SyncStockHandler)
    app.add(UpdateStockHandler)
    return app
