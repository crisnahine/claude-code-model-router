"""POST /preferences/export: exports preferences for a date range."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import NotificationsHandler
from ..clients.accounts import AccountsClient
from ..clients.documents import DocumentsClient
from ..clients.sms_gateway import SmsGatewayClient
from ..events import publish
from ..models import Preference
from ..store import PreferenceStore
from ..validation import require_fields, validate_preference


class ExportPreferencesHandler(NotificationsHandler):
    route = "POST /preferences/export"
    deadline_seconds = 45

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PreferenceStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.docs = DocumentsClient(ctx)
        self.sms = SmsGatewayClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("preference_id", "")
        preference = Preference.from_dict(body)
        if preference.status == "closed":
            raise Conflict("preference %s is closed" % preference.preference_id)
        store_reply = self.docs.store({"preference_id": preference.preference_id, "opted_in": preference.opted_in})
        if not preference.customer_id:
            raise BadRequest("customer_id is required")
        pdf = self.docs.render_pdf({"preference_id": preference.preference_id, "customer_id": preference.customer_id})
        if pdf.get("error"):
            raise Conflict(pdf["error"])
        members = retry_call(self.account_service.list_members, {"preference_id": preference.preference_id})
        if not members:
            raise NotFound("no list members for %s" % preference.preference_id)
        text = self.sms.send_text({"preference_id": preference.preference_id, "customer_id": preference.customer_id})
        self.log.info("send_text for %s: %s", preference.preference_id, text.get("status"))
        self.store.save(preference)
        return self.respond(202, preference.to_dict())
