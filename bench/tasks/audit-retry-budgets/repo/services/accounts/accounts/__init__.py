"""The accounts service."""
from service_base import App

from .handlers.cancel_account import CancelAccountHandler
from .handlers.cancel_member import CancelMemberHandler
from .handlers.export_accounts import ExportAccountsHandler
from .handlers.list_accounts import ListAccountsHandler
from .handlers.update_member import UpdateMemberHandler

VERSION = "1.5.0"


def create_app(ctx):
    app = App("accounts", ctx)
    app.add(CancelAccountHandler)
    app.add(CancelMemberHandler)
    app.add(ExportAccountsHandler)
    app.add(ListAccountsHandler)
    app.add(UpdateMemberHandler)
    return app
