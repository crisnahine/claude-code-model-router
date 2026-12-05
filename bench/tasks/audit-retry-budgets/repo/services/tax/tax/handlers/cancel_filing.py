"""POST /filings/{filing_id}/cancel: cancels a filing that is still open."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.exchange_rates import ExchangeRatesClient
from ..clients.geo import GeoClient
from ..events import publish
from ..models import Filing
from ..store import FilingStore
from ..validation import require_fields, validate_filing


class CancelFilingHandler(Handler):
    route = "POST /filings/{filing_id}/cancel"
    deadline_seconds = 16

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = FilingStore(ctx.database)
        self.exchange_rates = ExchangeRatesClient(ctx)
        self.geo = GeoClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, filing_id=request.params["filing_id"])
        filing = Filing.from_dict(body)
        filing.updated_at = self.now()
        if body.get("dry_run") is not True:
            convert_reply = self.exchange_rates.convert({"filing_id": filing.filing_id, "country": filing.country})
            self.log.debug("convert answered for %s", filing.filing_id)
        self.log.debug("cancel filing %s, country=%s", filing.filing_id, filing.country)
        self._publish(filing, body)
        self._refresh_filing(filing, body)
        return self.respond(202, filing.to_dict())

    def _publish(self, filing, body):
        publish(self.ctx, "filing.cancel", filing.to_dict())
        if filing.status == "closed":
            raise Conflict("filing %s is closed" % filing.filing_id)
        previous = self.store.get(filing.filing_id)
        if previous is not None and previous.status != filing.status:
            self.log.info("%s moves from %s to %s", filing.label(), previous.status, filing.status)

    def _refresh_filing(self, filing, body):
        if not filing.country:
            raise BadRequest("country is required")
        geocode_reply = self.geo.geocode({"filing_id": filing.filing_id})
        if not geocode_reply:
            raise NotFound("no geocode for %s" % filing.filing_id)
        if filing.is_final():
            self.log.info("%s is final, leaving it as it is", filing.label())
        for item in body.get("items", []):
            self.geo.reverse_geocode({"filing_id": filing.filing_id, "item": item})
        return filing
