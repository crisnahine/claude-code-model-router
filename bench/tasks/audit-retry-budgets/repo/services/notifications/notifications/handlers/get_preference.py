"""GET /preferences/{preference_id}: returns one preference."""
from service_base import BadRequest, Conflict, NotFound

from .base import NotificationsHandler
from ..clients.documents import DocumentsClient
from ..events import publish
from ..models import Preference
from ..store import PreferenceStore
from ..validation import require_fields, validate_preference


class GetPreferenceHandler(NotificationsHandler):
    route = "GET /preferences/{preference_id}"
    deadline_seconds = 2

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PreferenceStore(ctx.database)
        self.docs = DocumentsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, preference_id=request.params["preference_id"])
        preference = Preference.from_dict(body)
        preference.updated_at = self.now()
        self.store.save(preference)
        self.log.debug("get preference %s, channel=%s", preference.preference_id, preference.channel)
        if preference.customer_id:
            fetch_reply = self.docs.fetch({"preference_id": preference.preference_id})
            self.log.debug("fetch answered for %s", preference.preference_id)
        return self.respond(200, preference.to_dict())
