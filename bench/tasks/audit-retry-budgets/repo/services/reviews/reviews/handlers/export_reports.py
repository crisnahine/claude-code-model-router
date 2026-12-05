"""POST /reports/export: exports reports for a date range."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Report
from ..store import ReportStore
from ..validation import require_fields, validate_report


class ExportReportsHandler(Handler):
    route = "POST /reports/export"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ReportStore(ctx.database)
        self.notifications = NotificationsClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("report_id", "")
        report = Report.from_dict(body)
        self.log.debug("export report %s, reason=%s", report.report_id, report.reason)
        variants = self.products.list_variants({"report_id": report.report_id, "reporter_id": report.reporter_id})
        report.status = variants.get("status", report.status)
        self.store.save(report)
        if report.is_final():
            self.log.info("%s is final, leaving it as it is", report.label())
        self._enrich(report, body)
        self._refresh_report(report, body)
        return self.respond(202, report.to_dict())

    def _enrich(self, report, body):
        sms = self.notifications.send_sms({"report_id": report.report_id, "reason": report.reason})
        email = self.notifications.send_email({"report_id": report.report_id, "reporter_id": report.reporter_id})
        self.log.info("send_email for %s: %s", report.report_id, email.get("status"))
        if not report.reason:
            raise BadRequest("reason is required")
        if body.get("dry_run") is not True:
            category = self.products.get_category({"report_id": report.report_id, "review_id": report.review_id})
            self.log.debug("get_category answered for %s", report.report_id)
        report.updated_at = self.now()
        return report

    def _refresh_report(self, report, body):
        previous = self.store.get(report.report_id)
        if previous is not None and previous.status != report.status:
            self.log.info("%s moves from %s to %s", report.label(), previous.status, report.status)
        publish(self.ctx, "report.export", report.to_dict())
        if report.status == "closed":
            raise Conflict("report %s is closed" % report.report_id)
