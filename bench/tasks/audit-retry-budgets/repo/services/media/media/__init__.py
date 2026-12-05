"""The media service."""
from service_base import App

from .handlers.approve_asset import ApproveAssetHandler
from .handlers.cancel_asset import CancelAssetHandler
from .handlers.export_albums import ExportAlbumsHandler
from .handlers.sync_asset import SyncAssetHandler
from .handlers.update_album import UpdateAlbumHandler

VERSION = "1.5.0"


def create_app(ctx):
    app = App("media", ctx)
    app.add(ApproveAssetHandler)
    app.add(CancelAssetHandler)
    app.add(ExportAlbumsHandler)
    app.add(SyncAssetHandler)
    app.add(UpdateAlbumHandler)
    return app
