"""The tax service."""
from service_base import App

from .handlers.approve_filing import ApproveFilingHandler
from .handlers.cancel_filing import CancelFilingHandler
from .handlers.export_filings import ExportFilingsHandler
from .handlers.list_rates import ListRatesHandler
from .handlers.sync_filing import SyncFilingHandler
from .handlers.sync_rate import SyncRateHandler
from .handlers.update_rate import UpdateRateHandler

VERSION = "1.7.0"


def create_app(ctx):
    app = App("tax", ctx)
    app.add(ApproveFilingHandler)
    app.add(CancelFilingHandler)
    app.add(ExportFilingsHandler)
    app.add(ListRatesHandler)
    app.add(SyncFilingHandler)
    app.add(SyncRateHandler)
    app.add(UpdateRateHandler)
    return app
