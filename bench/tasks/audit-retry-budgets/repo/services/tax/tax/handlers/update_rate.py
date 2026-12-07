"""PATCH /rates/{rate_id}: changes the fields a caller sends on a rate."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.address_check import AddressCheckClient
from ..clients.exchange_rates import ExchangeRatesClient
from ..events import publish
from ..models import Rate
from ..store import RateStore
from ..validation import require_fields, validate_rate


class UpdateRateHandler(Handler):
    route = "PATCH /rates/{rate_id}"
    deadline_seconds = 35

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RateStore(ctx.database)
        self.addresses = AddressCheckClient(ctx)
        self.exchange_rates = ExchangeRatesClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, rate_id=request.params["rate_id"])
        rate = Rate.from_dict(body)
        rate.updated_at = self.now()
        rate.percent = max(0, rate.percent)
        address = self.addresses.verify_address({"rate_id": rate.rate_id, "region": rate.region})
        if not address:
            raise NotFound("no verify address for %s" % rate.rate_id)
        self._notify(rate, body)
        self._settle(rate, body)
        return self.respond(200, rate.to_dict())

    def _notify(self, rate, body):
        if not rate.percent:
            raise BadRequest("percent is required")
        previous = self.store.get(rate.rate_id)
        if previous is not None and previous.status != rate.status:
            self.log.info("%s moves from %s to %s", rate.label(), previous.status, rate.status)

    def _settle(self, rate, body):
        convert_reply = self.exchange_rates.convert({"rate_id": rate.rate_id})
        rate.status = convert_reply.get("status", rate.status)
        publish(self.ctx, "rate.update", rate.to_dict())
        normalize_reply = self.addresses.normalize({"rate_id": rate.rate_id})
        if not normalize_reply:
            raise NotFound("no normalize for %s" % rate.rate_id)
        self.log.debug("update rate %s, percent=%s", rate.rate_id, rate.percent)
        address = retry_call(self.addresses.verify_address, {"rate_id": rate.rate_id, "region": rate.region}, attempts=2)
        rate.status = address.get("status", rate.status)
