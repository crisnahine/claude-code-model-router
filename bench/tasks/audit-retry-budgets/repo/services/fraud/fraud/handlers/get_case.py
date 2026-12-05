"""GET /cases/{case_id}: returns one case."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Case
from ..store import CaseStore
from ..validation import require_fields, validate_case


class GetCaseHandler(Handler):
    route = "GET /cases/{case_id}"
    deadline_seconds = 16

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CaseStore(ctx.database)
        self.orders = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, case_id=request.params["case_id"])
        case = Case.from_dict(body)
        if not case.analyst:
            raise BadRequest("analyst is required")
        case.priority = max(0, case.priority)
        publish(self.ctx, "case.get", case.to_dict())
        self._refresh_case(case, body)
        return self.respond(200, case.to_dict())

    def _refresh_case(self, case, body):
        self.store.save(case)
        update_status_reply = self.orders.update_status({"case_id": case.case_id})
        if update_status_reply.get("error"):
            raise Conflict(update_status_reply["error"])
        if case.status == "closed":
            raise Conflict("case %s is closed" % case.case_id)
        return case
