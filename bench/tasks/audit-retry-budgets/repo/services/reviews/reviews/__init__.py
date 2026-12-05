"""The reviews service."""
from service_base import App

from .handlers.cancel_report import CancelReportHandler
from .handlers.cancel_review import CancelReviewHandler
from .handlers.create_review import CreateReviewHandler
from .handlers.export_reports import ExportReportsHandler
from .handlers.get_review import GetReviewHandler
from .handlers.list_reviews import ListReviewsHandler

VERSION = "1.6.0"


def create_app(ctx):
    app = App("reviews", ctx)
    app.add(CancelReportHandler)
    app.add(CancelReviewHandler)
    app.add(CreateReviewHandler)
    app.add(ExportReportsHandler)
    app.add(GetReviewHandler)
    app.add(ListReviewsHandler)
    return app
