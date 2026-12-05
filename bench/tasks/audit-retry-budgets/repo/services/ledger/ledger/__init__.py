"""The ledger service."""
from service_base import App

from .handlers.approve_entry import ApproveEntryHandler
from .handlers.cancel_period import CancelPeriodHandler
from .handlers.create_period import CreatePeriodHandler
from .handlers.get_period import GetPeriodHandler
from .handlers.list_entries import ListEntriesHandler
from .handlers.update_entry import UpdateEntryHandler

VERSION = "1.6.0"


def create_app(ctx):
    app = App("ledger", ctx)
    app.add(ApproveEntryHandler)
    app.add(CancelPeriodHandler)
    app.add(CreatePeriodHandler)
    app.add(GetPeriodHandler)
    app.add(ListEntriesHandler)
    app.add(UpdateEntryHandler)
    return app
