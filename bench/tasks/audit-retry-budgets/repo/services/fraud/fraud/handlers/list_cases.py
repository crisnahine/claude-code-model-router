"""GET /cases: lists the cases a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.geo import GeoClient
from ..events import publish
from ..models import Case
from ..store import CaseStore
from ..validation import require_fields, validate_case


class ListCasesHandler(Handler):
    route = "GET /cases"
    deadline_seconds = 28

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = CaseStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.geo = GeoClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("case_id", "")
        case = Case.from_dict(body)
        if case.status == "closed":
            raise Conflict("case %s is closed" % case.case_id)
        case.priority = max(0, case.priority)
        self.store.save(case)
        if case.order_id:
            geocode_reply = self.geo.geocode({"case_id": case.case_id, "analyst": case.analyst})
            self.log.debug("geocode answered for %s", case.case_id)
        reverse_geocode_reply = self.geo.reverse_geocode({"case_id": case.case_id, "priority": case.priority})
        publish(self.ctx, "case.list", case.to_dict())
        if case.order_id:
            members = self.accounts.list_members({"case_id": case.case_id})
            self.log.debug("list_members answered for %s", case.case_id)
        return self.respond(200, case.to_dict())
