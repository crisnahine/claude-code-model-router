"""The delivery service."""
from service_base import App

from .handlers.approve_slot import ApproveSlotHandler
from .handlers.create_route import CreateRouteHandler
from .handlers.export_routes import ExportRoutesHandler
from .handlers.export_slots import ExportSlotsHandler
from .handlers.sync_slot import SyncSlotHandler

VERSION = "1.5.0"


def create_app(ctx):
    app = App("delivery", ctx)
    app.add(ApproveSlotHandler)
    app.add(CreateRouteHandler)
    app.add(ExportRoutesHandler)
    app.add(ExportSlotsHandler)
    app.add(SyncSlotHandler)
    return app
