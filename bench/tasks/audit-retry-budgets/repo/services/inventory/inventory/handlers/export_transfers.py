"""POST /transfers/export: exports transfers for a date range."""
from service_base import BadRequest, Conflict, NotFound

from .base import InventoryHandler
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Transfer
from ..store import TransferStore
from ..validation import require_fields, validate_transfer


class ExportTransfersHandler(InventoryHandler):
    route = "POST /transfers/export"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = TransferStore(ctx.database)
        self.notifications = NotificationsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("transfer_id", "")
        transfer = Transfer.from_dict(body)
        if transfer.is_final():
            self.log.info("%s is final, leaving it as it is", transfer.label())
        email = self.notifications.send_email({"transfer_id": transfer.transfer_id})
        self.log.info("send_email for %s: %s", transfer.transfer_id, email.get("status"))
        if transfer.status == "closed":
            raise Conflict("transfer %s is closed" % transfer.transfer_id)
        previous = self.store.get(transfer.transfer_id)
        if previous is not None and previous.status != transfer.status:
            self.log.info("%s moves from %s to %s", transfer.label(), previous.status, transfer.status)
        return self.respond(202, transfer.to_dict())
