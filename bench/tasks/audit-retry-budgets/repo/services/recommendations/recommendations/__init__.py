"""The recommendations service."""
from service_base import App

from .handlers.cancel_feed import CancelFeedHandler
from .handlers.get_experiment import GetExperimentHandler
from .handlers.get_feed import GetFeedHandler
from .handlers.list_experiments import ListExperimentsHandler
from .handlers.list_feeds import ListFeedsHandler
from .handlers.sync_experiment import SyncExperimentHandler
from .handlers.sync_feed import SyncFeedHandler

VERSION = "1.7.0"


def create_app(ctx):
    app = App("recommendations", ctx)
    app.add(CancelFeedHandler)
    app.add(GetExperimentHandler)
    app.add(GetFeedHandler)
    app.add(ListExperimentsHandler)
    app.add(ListFeedsHandler)
    app.add(SyncExperimentHandler)
    app.add(SyncFeedHandler)
    return app
