"""The identity service."""
from service_base import App

from .handlers.approve_login import ApproveLoginHandler
from .handlers.create_login import CreateLoginHandler
from .handlers.export_logins import ExportLoginsHandler
from .handlers.list_tokens import ListTokensHandler
from .handlers.update_token import UpdateTokenHandler

VERSION = "1.5.0"


def create_app(ctx):
    app = App("identity", ctx)
    app.add(ApproveLoginHandler)
    app.add(CreateLoginHandler)
    app.add(ExportLoginsHandler)
    app.add(ListTokensHandler)
    app.add(UpdateTokenHandler)
    return app
