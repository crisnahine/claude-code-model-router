"""The notifications service."""
from service_base import App

from .handlers.create_message import CreateMessageHandler
from .handlers.export_messages import ExportMessagesHandler
from .handlers.export_preferences import ExportPreferencesHandler
from .handlers.get_preference import GetPreferenceHandler
from .handlers.list_messages import ListMessagesHandler

VERSION = "1.5.0"


def create_app(ctx):
    app = App("notifications", ctx)
    app.add(CreateMessageHandler)
    app.add(ExportMessagesHandler)
    app.add(ExportPreferencesHandler)
    app.add(GetPreferenceHandler)
    app.add(ListMessagesHandler)
    return app
