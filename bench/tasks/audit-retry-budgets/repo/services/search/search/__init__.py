"""The search service."""
from service_base import App

from .handlers.approve_query import ApproveQueryHandler
from .handlers.cancel_query import CancelQueryHandler
from .handlers.cancel_synonym import CancelSynonymHandler
from .handlers.create_query import CreateQueryHandler
from .handlers.sync_synonym import SyncSynonymHandler
from .handlers.update_synonym import UpdateSynonymHandler

VERSION = "1.6.0"


def create_app(ctx):
    app = App("search", ctx)
    app.add(ApproveQueryHandler)
    app.add(CancelQueryHandler)
    app.add(CancelSynonymHandler)
    app.add(CreateQueryHandler)
    app.add(SyncSynonymHandler)
    app.add(UpdateSynonymHandler)
    return app
