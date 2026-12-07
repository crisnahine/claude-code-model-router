"""POST /filings/{filing_id}/sync: brings a filing in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.address_check import AddressCheckClient
from ..clients.exchange_rates import ExchangeRatesClient
from ..events import publish
from ..models import Filing
from ..store import FilingStore
from ..validation import require_fields, validate_filing


class SyncFilingHandler(Handler):
    route = "POST /filings/{filing_id}/sync"
    deadline_seconds = 19

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = FilingStore(ctx.database)
        self.addresses = AddressCheckClient(ctx)
        self.fx = ExchangeRatesClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, filing_id=request.params["filing_id"])
        filing = Filing.from_dict(body)
        self.store.save(filing)
        filing.updated_at = self.now()
        if filing.status != "closed":
            normalize_reply = self.addresses.normalize({"filing_id": filing.filing_id, "period": filing.period})
            self.log.debug("normalize answered for %s", filing.filing_id)
        filing.total_cents = max(0, filing.total_cents)
        if filing.country:
            latest_rates_reply = self.fx.latest_rates({"filing_id": filing.filing_id, "period": filing.period})
            self.log.debug("latest_rates answered for %s", filing.filing_id)
        if filing.status != "closed":
            convert_reply = self.fx.convert({"filing_id": filing.filing_id, "country": filing.country})
            self.log.debug("convert answered for %s", filing.filing_id)
        return self.respond(200, filing.to_dict())
