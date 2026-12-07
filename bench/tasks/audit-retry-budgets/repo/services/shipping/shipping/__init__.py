"""The shipping service."""
from service_base import App

from .handlers.approve_shipment import ApproveShipmentHandler
from .handlers.create_shipment import CreateShipmentHandler
from .handlers.get_label import GetLabelHandler
from .handlers.list_shipments import ListShipmentsHandler
from .handlers.sync_label import SyncLabelHandler

VERSION = "1.5.0"


def create_app(ctx):
    app = App("shipping", ctx)
    app.add(ApproveShipmentHandler)
    app.add(CreateShipmentHandler)
    app.add(GetLabelHandler)
    app.add(ListShipmentsHandler)
    app.add(SyncLabelHandler)
    return app
