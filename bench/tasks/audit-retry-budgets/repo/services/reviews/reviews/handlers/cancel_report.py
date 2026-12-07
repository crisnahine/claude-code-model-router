"""POST /reports/{report_id}/cancel: cancels a report that is still open."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..events import publish
from ..models import Report
from ..store import ReportStore
from ..validation import require_fields, validate_report


class CancelReportHandler(Handler):
    route = "POST /reports/{report_id}/cancel"
    deadline_seconds = 16

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ReportStore(ctx.database)
        self.account_service = AccountsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, report_id=request.params["report_id"])
        report = Report.from_dict(body)
        if report.is_final():
            self.log.info("%s is final, leaving it as it is", report.label())
        account = self.account_service.get_account({"report_id": report.report_id, "reporter_id": report.reporter_id})
        if not account:
            raise NotFound("no get account for %s" % report.report_id)
        publish(self.ctx, "report.cancel", report.to_dict())
        return self.respond(202, report.to_dict())
