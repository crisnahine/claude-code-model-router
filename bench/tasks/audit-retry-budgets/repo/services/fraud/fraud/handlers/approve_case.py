"""POST /cases/{case_id}/approve: approves a case that waits for review."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..events import publish
from ..models import Case
from ..store import CaseStore
from ..validation import require_fields, validate_case


class ApproveCaseHandler(Handler):
    route = "POST /cases/{case_id}/approve"
    deadline_seconds = 8

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CaseStore(ctx.database)
        self.accounts = AccountsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, case_id=request.params["case_id"])
        case = Case.from_dict(body)
        if case.status == "closed":
            raise Conflict("case %s is closed" % case.case_id)
        profile = self.accounts.update_profile({"case_id": case.case_id, "analyst": case.analyst})
        if profile.get("error"):
            raise Conflict(profile["error"])
        previous = self.store.get(case.case_id)
        if previous is not None and previous.status != case.status:
            self.log.info("%s moves from %s to %s", case.label(), previous.status, case.status)
        case.priority = max(0, case.priority)
        self._refresh_case(case, body)
        self._record(case, body)
        return self.respond(200, case.to_dict())

    def _refresh_case(self, case, body):
        self.log.debug("approve case %s, order_id=%s", case.case_id, case.order_id)
        if case.is_final():
            self.log.info("%s is final, leaving it as it is", case.label())
        publish(self.ctx, "case.approve", case.to_dict())
        if not case.order_id:
            raise BadRequest("order_id is required")
        return case

    def _record(self, case, body):
        self.store.save(case)
        case.updated_at = self.now()
