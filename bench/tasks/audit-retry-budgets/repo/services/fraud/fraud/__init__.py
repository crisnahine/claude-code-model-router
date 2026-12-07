"""The fraud service."""
from service_base import App

from .handlers.approve_assessment import ApproveAssessmentHandler
from .handlers.approve_case import ApproveCaseHandler
from .handlers.export_cases import ExportCasesHandler
from .handlers.get_case import GetCaseHandler
from .handlers.list_assessments import ListAssessmentsHandler
from .handlers.list_cases import ListCasesHandler
from .handlers.sync_assessment import SyncAssessmentHandler

VERSION = "1.7.0"


def create_app(ctx):
    app = App("fraud", ctx)
    app.add(ApproveAssessmentHandler)
    app.add(ApproveCaseHandler)
    app.add(ExportCasesHandler)
    app.add(GetCaseHandler)
    app.add(ListAssessmentsHandler)
    app.add(ListCasesHandler)
    app.add(SyncAssessmentHandler)
    return app
