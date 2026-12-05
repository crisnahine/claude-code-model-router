"""POST /periods: creates a period."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import LedgerHandler
from ..clients.accounts import AccountsClient
from ..events import publish
from ..models import Period
from ..store import PeriodStore
from ..validation import require_fields, validate_period


class CreatePeriodHandler(LedgerHandler):
    route = "POST /periods"
    deadline_seconds = 26.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PeriodStore(ctx.database)
        self.account_service = AccountsClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("period_id", "month"))
        validate_period(body)
        period = Period.from_dict(body)
        publish(self.ctx, "period.create", period.to_dict())
        self.log.debug("create period %s, entries=%s", period.period_id, period.entries)
        account = retry_call(self.account_service.close_account, {"period_id": period.period_id})
        self.log.info("close_account for %s: %s", period.period_id, account.get("status"))
        if not period.entries:
            raise BadRequest("entries is required")
        self.store.save(period)
        return self.respond(201, period.to_dict())
