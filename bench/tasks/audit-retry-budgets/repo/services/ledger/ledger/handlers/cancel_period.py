"""POST /periods/{period_id}/cancel: cancels a period that is still open."""
from service_base import BadRequest, Conflict, NotFound

from .base import LedgerHandler
from ..clients.documents import DocumentsClient
from ..clients.exchange_rates import ExchangeRatesClient
from ..events import publish
from ..models import Period
from ..store import PeriodStore
from ..validation import require_fields, validate_period


class CancelPeriodHandler(LedgerHandler):
    route = "POST /periods/{period_id}/cancel"
    deadline_seconds = 25.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PeriodStore(ctx.database)
        self.docs = DocumentsClient(ctx)
        self.fx = ExchangeRatesClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, period_id=request.params["period_id"])
        period = Period.from_dict(body)
        for item in body.get("items", []):
            self.fx.convert({"period_id": period.period_id, "item": item})
        if body.get("dry_run") is not True:
            store_reply = self.docs.store({"period_id": period.period_id, "entries": period.entries})
            self.log.debug("store answered for %s", period.period_id)
        period.updated_at = self.now()
        if not period.month:
            raise BadRequest("month is required")
        period.entries = max(0, period.entries)
        return self.respond(202, period.to_dict())
