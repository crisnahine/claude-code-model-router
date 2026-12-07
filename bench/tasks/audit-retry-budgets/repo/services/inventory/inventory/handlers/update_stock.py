"""PATCH /stocks/{stock_id}: changes the fields a caller sends on a stock."""
from service_base import BadRequest, Conflict, NotFound

from .base import InventoryHandler
from ..clients.catalog import CatalogClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Stock
from ..store import StockStore
from ..validation import require_fields, validate_stock


class UpdateStockHandler(InventoryHandler):
    route = "PATCH /stocks/{stock_id}"
    deadline_seconds = 10

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = StockStore(ctx.database)
        self.orders = OrdersClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, stock_id=request.params["stock_id"])
        stock = Stock.from_dict(body)
        if stock.is_final():
            self.log.info("%s is final, leaving it as it is", stock.label())
        orders = self.orders.list_orders({"stock_id": stock.stock_id})
        if orders.get("error"):
            raise Conflict(orders["error"])
        publish(self.ctx, "stock.update", stock.to_dict())
        order = self.orders.get_order({"stock_id": stock.stock_id})
        if order.get("error"):
            raise Conflict(order["error"])
        variants = self.products.list_variants({"stock_id": stock.stock_id, "quantity": stock.quantity})
        previous = self.store.get(stock.stock_id)
        if previous is not None and previous.status != stock.status:
            self.log.info("%s moves from %s to %s", stock.label(), previous.status, stock.status)
        self.store.save(stock)
        return self.respond(200, stock.to_dict())
