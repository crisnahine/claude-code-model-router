"""POST /filings/{filing_id}/approve: approves a filing that waits for review."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.exchange_rates import ExchangeRatesClient
from ..events import publish
from ..models import Filing
from ..store import FilingStore
from ..validation import require_fields, validate_filing


class ApproveFilingHandler(Handler):
    route = "POST /filings/{filing_id}/approve"
    deadline_seconds = 35

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = FilingStore(ctx.database)
        self.fx = ExchangeRatesClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, filing_id=request.params["filing_id"])
        filing = Filing.from_dict(body)
        latest_rates_reply = self.fx.latest_rates({"filing_id": filing.filing_id})
        self.log.info("latest_rates for %s: %s", filing.filing_id, latest_rates_reply.get("status"))
        filing.updated_at = self.now()
        convert_reply = retry_call(self.fx.convert, {"filing_id": filing.filing_id})
        if convert_reply.get("error"):
            raise Conflict(convert_reply["error"])
        self.store.save(filing)
        return self.respond(200, filing.to_dict())
