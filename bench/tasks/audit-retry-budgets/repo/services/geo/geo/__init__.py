"""The geo service."""
from service_base import App

from .handlers.approve_zone import ApproveZoneHandler
from .handlers.create_place import CreatePlaceHandler
from .handlers.create_zone import CreateZoneHandler
from .handlers.get_place import GetPlaceHandler
from .handlers.list_places import ListPlacesHandler
from .handlers.update_zone import UpdateZoneHandler

VERSION = "1.6.0"


def create_app(ctx):
    app = App("geo", ctx)
    app.add(ApproveZoneHandler)
    app.add(CreatePlaceHandler)
    app.add(CreateZoneHandler)
    app.add(GetPlaceHandler)
    app.add(ListPlacesHandler)
    app.add(UpdateZoneHandler)
    return app
