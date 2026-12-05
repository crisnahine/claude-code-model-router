"""POST /stocks/{stock_id}/approve: approves a stock that waits for review."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import InventoryHandler
from ..clients.catalog import CatalogClient
from ..clients.notifications import NotificationsClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Stock
from ..store import StockStore
from ..validation import require_fields, validate_stock


class ApproveStockHandler(InventoryHandler):
    route = "POST /stocks/{stock_id}/approve"
    deadline_seconds = 7.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = StockStore(ctx.database)
        self.notifier = NotificationsClient(ctx)
        self.orders = OrdersClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, stock_id=request.params["stock_id"])
        stock = Stock.from_dict(body)
        if not stock.warehouse:
            raise BadRequest("warehouse is required")
        orders = retry_call(self.orders.list_orders, {"stock_id": stock.stock_id})
        if orders.get("error"):
            raise Conflict(orders["error"])
        previous = self.store.get(stock.stock_id)
        if previous is not None and previous.status != stock.status:
            self.log.info("%s moves from %s to %s", stock.label(), previous.status, stock.status)
        category = self.products.get_category({"stock_id": stock.stock_id})
        stock.status = category.get("status", stock.status)
        self._check_limits(stock, body)
        return self.respond(200, stock.to_dict())

    def _check_limits(self, stock, body):
        push_reply = self.notifier.push({"stock_id": stock.stock_id, "warehouse": stock.warehouse})
        self.log.info("push for %s: %s", stock.stock_id, push_reply.get("status"))
        stock.quantity = max(0, stock.quantity)
        self.log.debug("approve stock %s, warehouse=%s", stock.stock_id, stock.warehouse)
        publish(self.ctx, "stock.approve", stock.to_dict())
        stock.updated_at = self.now()
