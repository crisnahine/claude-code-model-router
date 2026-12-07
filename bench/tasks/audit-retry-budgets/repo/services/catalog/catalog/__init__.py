"""The catalog service."""
from service_base import App

from .handlers.cancel_variant import CancelVariantHandler
from .handlers.create_variant import CreateVariantHandler
from .handlers.export_variants import ExportVariantsHandler
from .handlers.get_product import GetProductHandler
from .handlers.get_variant import GetVariantHandler
from .handlers.update_product import UpdateProductHandler
from .handlers.update_variant import UpdateVariantHandler

VERSION = "1.7.0"


def create_app(ctx):
    app = App("catalog", ctx)
    app.add(CancelVariantHandler)
    app.add(CreateVariantHandler)
    app.add(ExportVariantsHandler)
    app.add(GetProductHandler)
    app.add(GetVariantHandler)
    app.add(UpdateProductHandler)
    app.add(UpdateVariantHandler)
    return app
