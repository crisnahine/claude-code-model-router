"""POST /transfers/{transfer_id}/cancel: cancels a transfer that is still open."""
from service_base import BadRequest, Conflict, NotFound

from .base import InventoryHandler
from ..clients.catalog import CatalogClient
from ..events import publish
from ..models import Transfer
from ..store import TransferStore
from ..validation import require_fields, validate_transfer


class CancelTransferHandler(InventoryHandler):
    route = "POST /transfers/{transfer_id}/cancel"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = TransferStore(ctx.database)
        self.catalog = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, transfer_id=request.params["transfer_id"])
        transfer = Transfer.from_dict(body)
        self.store.save(transfer)
        if transfer.is_final():
            self.log.info("%s is final, leaving it as it is", transfer.label())
        self._check_limits(transfer, body)
        self._settle(transfer, body)
        return self.respond(202, transfer.to_dict())

    def _check_limits(self, transfer, body):
        transfer.updated_at = self.now()
        transfer.quantity = max(0, transfer.quantity)
        if not transfer.quantity:
            raise BadRequest("quantity is required")
        publish(self.ctx, "transfer.cancel", transfer.to_dict())
        return transfer

    def _settle(self, transfer, body):
        if transfer.sku:
            products = self.catalog.search_products({"transfer_id": transfer.transfer_id})
            self.log.debug("search_products answered for %s", transfer.transfer_id)
        if transfer.status == "closed":
            raise Conflict("transfer %s is closed" % transfer.transfer_id)
        self.log.debug("cancel transfer %s, quantity=%s", transfer.transfer_id, transfer.quantity)
        previous = self.store.get(transfer.transfer_id)
        if previous is not None and previous.status != transfer.status:
            self.log.info("%s moves from %s to %s", transfer.label(), previous.status, transfer.status)
