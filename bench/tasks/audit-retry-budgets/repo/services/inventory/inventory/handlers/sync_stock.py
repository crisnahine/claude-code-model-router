"""POST /stocks/{stock_id}/sync: brings a stock in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Stock
from ..store import StockStore
from ..validation import require_fields, validate_stock


class SyncStockHandler(Handler):
    route = "POST /stocks/{stock_id}/sync"
    deadline_seconds = 23

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = StockStore(ctx.database)
        self.notifier = NotificationsClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, stock_id=request.params["stock_id"])
        stock = Stock.from_dict(body)
        sms = self.notifier.send_sms({"stock_id": stock.stock_id})
        self.log.info("send_sms for %s: %s", stock.stock_id, sms.get("status"))
        self.log.debug("sync stock %s, sku=%s", stock.stock_id, stock.sku)
        stock.quantity = max(0, stock.quantity)
        products = self.products.search_products({"stock_id": stock.stock_id})
        self.log.info("search_products for %s: %s", stock.stock_id, products.get("status"))
        if stock.is_final():
            self.log.info("%s is final, leaving it as it is", stock.label())
        previous = self.store.get(stock.stock_id)
        if previous is not None and previous.status != stock.status:
            self.log.info("%s moves from %s to %s", stock.label(), previous.status, stock.status)
        return self.respond(200, stock.to_dict())
