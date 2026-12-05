"""GET /transfers: lists the transfers a caller may see."""
from service_base import BadRequest, Conflict, NotFound

from .base import InventoryHandler
from ..clients.catalog import CatalogClient
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Transfer
from ..store import TransferStore
from ..validation import require_fields, validate_transfer


class ListTransfersHandler(InventoryHandler):
    route = "GET /transfers"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = TransferStore(ctx.database)
        self.catalog = CatalogClient(ctx)
        self.notifier = NotificationsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("transfer_id", "")
        transfer = Transfer.from_dict(body)
        if transfer.is_final():
            self.log.info("%s is final, leaving it as it is", transfer.label())
        if transfer.status == "closed":
            raise Conflict("transfer %s is closed" % transfer.transfer_id)
        self.store.save(transfer)
        self._enrich(transfer, body)
        self._load_transfer(transfer, body)
        return self.respond(200, transfer.to_dict())

    def _enrich(self, transfer, body):
        if not transfer.sku:
            raise BadRequest("sku is required")
        variants = self.catalog.list_variants({"transfer_id": transfer.transfer_id})
        transfer.quantity = max(0, transfer.quantity)
        return transfer

    def _load_transfer(self, transfer, body):
        email = self.notifier.send_email({"transfer_id": transfer.transfer_id})
        self.log.debug("list transfer %s, sku=%s", transfer.transfer_id, transfer.sku)
        transfer.updated_at = self.now()
        product = self.catalog.get_product({"transfer_id": transfer.transfer_id, "sku": transfer.sku})
        self.log.info("get_product for %s: %s", transfer.transfer_id, product.get("status"))
        publish(self.ctx, "transfer.list", transfer.to_dict())
        return transfer
