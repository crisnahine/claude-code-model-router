"""The invoicing service."""
from service_base import App

from .handlers.cancel_invoice import CancelInvoiceHandler
from .handlers.export_invoices import ExportInvoicesHandler
from .handlers.export_reminders import ExportRemindersHandler
from .handlers.get_invoice import GetInvoiceHandler
from .handlers.update_invoice import UpdateInvoiceHandler

VERSION = "1.5.0"


def create_app(ctx):
    app = App("invoicing", ctx)
    app.add(CancelInvoiceHandler)
    app.add(ExportInvoicesHandler)
    app.add(ExportRemindersHandler)
    app.add(GetInvoiceHandler)
    app.add(UpdateInvoiceHandler)
    return app
