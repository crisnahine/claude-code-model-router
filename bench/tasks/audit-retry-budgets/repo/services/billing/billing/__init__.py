"""The billing service."""
from service_base import App

from .handlers.approve_credit import ApproveCreditHandler
from .handlers.create_charge import CreateChargeHandler
from .handlers.export_credits import ExportCreditsHandler
from .handlers.list_charges import ListChargesHandler
from .handlers.list_credits import ListCreditsHandler
from .handlers.sync_charge import SyncChargeHandler
from .handlers.update_charge import UpdateChargeHandler

VERSION = "1.7.0"


def create_app(ctx):
    app = App("billing", ctx)
    app.add(ApproveCreditHandler)
    app.add(CreateChargeHandler)
    app.add(ExportCreditsHandler)
    app.add(ListChargesHandler)
    app.add(ListCreditsHandler)
    app.add(SyncChargeHandler)
    app.add(UpdateChargeHandler)
    return app
