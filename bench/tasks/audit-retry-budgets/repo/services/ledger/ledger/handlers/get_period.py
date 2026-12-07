"""GET /periods/{period_id}: returns one period."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.documents import DocumentsClient
from ..clients.exchange_rates import ExchangeRatesClient
from ..events import publish
from ..models import Period
from ..store import PeriodStore
from ..validation import require_fields, validate_period


class GetPeriodHandler(Handler):
    route = "GET /periods/{period_id}"
    deadline_seconds = 25.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PeriodStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.documents = DocumentsClient(ctx)
        self.fx = ExchangeRatesClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, period_id=request.params["period_id"])
        period = Period.from_dict(body)
        convert_reply = self.fx.convert({"period_id": period.period_id, "entries": period.entries})
        if convert_reply.get("error"):
            raise Conflict(convert_reply["error"])
        period.updated_at = self.now()
        profile = self.account_service.update_profile({"period_id": period.period_id, "entries": period.entries})
        if not profile:
            raise NotFound("no update profile for %s" % period.period_id)
        self.store.save(period)
        publish(self.ctx, "period.get", period.to_dict())
        fetch_reply = self.documents.fetch({"period_id": period.period_id, "entries": period.entries})
        return self.respond(200, period.to_dict())
