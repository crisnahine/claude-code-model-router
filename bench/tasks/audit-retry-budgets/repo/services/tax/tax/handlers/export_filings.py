"""POST /filings/export: exports filings for a date range."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.address_check import AddressCheckClient
from ..clients.exchange_rates import ExchangeRatesClient
from ..events import publish
from ..models import Filing
from ..store import FilingStore
from ..validation import require_fields, validate_filing


class ExportFilingsHandler(Handler):
    route = "POST /filings/export"
    deadline_seconds = 27

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = FilingStore(ctx.database)
        self.address_check = AddressCheckClient(ctx)
        self.exchange_rates = ExchangeRatesClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("filing_id", "")
        filing = Filing.from_dict(body)
        previous = self.store.get(filing.filing_id)
        if previous is not None and previous.status != filing.status:
            self.log.info("%s moves from %s to %s", filing.label(), previous.status, filing.status)
        latest_rates_reply = self.exchange_rates.latest_rates({"filing_id": filing.filing_id, "period": filing.period})
        filing.total_cents = max(0, filing.total_cents)
        self.store.save(filing)
        if filing.is_final():
            self.log.info("%s is final, leaving it as it is", filing.label())
        self._notify(filing, body)
        self._check_limits(filing, body)
        return self.respond(202, filing.to_dict())

    def _notify(self, filing, body):
        publish(self.ctx, "filing.export", filing.to_dict())
        self.log.debug("export filing %s, country=%s", filing.filing_id, filing.country)
        if filing.status == "closed":
            raise Conflict("filing %s is closed" % filing.filing_id)
        latest_rates_reply = self.exchange_rates.latest_rates({"filing_id": filing.filing_id, "country": filing.country})
        filing.status = latest_rates_reply.get("status", filing.status)
        if not filing.country:
            raise BadRequest("country is required")
        return filing

    def _check_limits(self, filing, body):
        if body.get("dry_run") is not True:
            convert_reply = self.exchange_rates.convert({"filing_id": filing.filing_id})
            self.log.debug("convert answered for %s", filing.filing_id)
        filing.updated_at = self.now()
        for item in body.get("items", []):
            self.address_check.verify_address({"filing_id": filing.filing_id, "item": item})
