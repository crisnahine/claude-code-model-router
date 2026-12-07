"""The documents service."""
from service_base import App

from .handlers.create_template import CreateTemplateHandler
from .handlers.get_document import GetDocumentHandler
from .handlers.list_documents import ListDocumentsHandler
from .handlers.sync_template import SyncTemplateHandler
from .handlers.update_document import UpdateDocumentHandler
from .handlers.update_template import UpdateTemplateHandler

VERSION = "1.6.0"


def create_app(ctx):
    app = App("documents", ctx)
    app.add(CreateTemplateHandler)
    app.add(GetDocumentHandler)
    app.add(ListDocumentsHandler)
    app.add(SyncTemplateHandler)
    app.add(UpdateDocumentHandler)
    app.add(UpdateTemplateHandler)
    return app
