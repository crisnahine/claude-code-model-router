"""POST /cases/export: exports cases for a date range."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.orders import OrdersClient
from ..clients.payments import PaymentsClient
from ..events import publish
from ..models import Case
from ..store import CaseStore
from ..validation import require_fields, validate_case


class ExportCasesHandler(Handler):
    route = "POST /cases/export"
    deadline_seconds = 30

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CaseStore(ctx.database)
        self.order_service = OrdersClient(ctx)
        self.psp = PaymentsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("case_id", "")
        case = Case.from_dict(body)
        case.priority = max(0, case.priority)
        update_status_reply = self.order_service.update_status({"case_id": case.case_id, "priority": case.priority})
        self.log.info("update_status for %s: %s", case.case_id, update_status_reply.get("status"))
        previous = self.store.get(case.case_id)
        if previous is not None and previous.status != case.status:
            self.log.info("%s moves from %s to %s", case.label(), previous.status, case.status)
        if not case.analyst:
            raise BadRequest("analyst is required")
        self._notify(case, body)
        self._enrich(case, body)
        return self.respond(202, case.to_dict())

    def _notify(self, case, body):
        if case.is_final():
            self.log.info("%s is final, leaving it as it is", case.label())
        case.updated_at = self.now()
        self.log.debug("export case %s, analyst=%s", case.case_id, case.analyst)
        if case.status == "closed":
            raise Conflict("case %s is closed" % case.case_id)
        return case

    def _enrich(self, case, body):
        self.store.save(case)
        for item in body.get("items", []):
            self.psp.void({"case_id": case.case_id, "item": item})
        publish(self.ctx, "case.export", case.to_dict())
        orders = self.order_service.list_orders({"case_id": case.case_id, "order_id": case.order_id})
        return case
