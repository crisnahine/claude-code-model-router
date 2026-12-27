"""The calls that the web shop makes, as plain functions of a request. The HTTP server in front of it is not in this repository."""
from stockroom.errors import (InvalidChange, LimitExceeded, NotEnoughStock, StorageUnavailable, UnknownChannel,
                              UnknownSku, UnknownWarehouse)
from stockroom.models import WEB, OrderLine

STATUS = {UnknownSku: 404, UnknownWarehouse: 404, UnknownChannel: 400, InvalidChange: 400, LimitExceeded: 409,
          NotEnoughStock: 409, StorageUnavailable: 503}
MAX_SKUS = 100


class Api:
    def __init__(self, levels, checkout, store=None):
        self._levels = levels
        self._checkout = checkout
        self._store = store

    def handle(self, method, path, query=None, body=None):
        """(status, answer) for one request. `query` maps names to text, `body` is the JSON that came with it."""
        query = query or {}
        parts = [part for part in path.split("/") if part]
        try:
            if method == "GET" and parts == ["internal", "cache"]:
                return 200, self._store.counters() if self._store else {"enabled": False}
            if method == "GET" and len(parts) == 2 and parts[0] == "stock":
                return 200, self._network(parts[1], query)
            if method == "GET" and len(parts) == 3 and parts[0] == "stock":
                return 200, self._listing(parts[1], parts[2], query)
            if method == "POST" and parts == ["baskets", "preview"]:
                return 200, self._preview(body)
            if method == "POST" and parts == ["orders"]:
                return 201, self._order(body)
        except tuple(STATUS) as error:
            return STATUS[type(error)], {"error": str(error)}
        return 404, {"error": "no such page"}

    def _network(self, sku, query):
        """The product page: can this be bought online?"""
        level = self._levels.get_network_level(sku.upper(), query.get("channel", WEB))
        return {"sku": level.sku, "available": level.available}

    def _listing(self, warehouse, skus, query):
        """A page of search results: /stock/HAL/TARP-3X3,ROPE-60-DRY"""
        wanted = [sku.strip().upper() for sku in skus.split(",") if sku.strip()]
        if not wanted or len(wanted) > MAX_SKUS:
            raise InvalidChange(f"ask for 1 to {MAX_SKUS} SKUs at a time")
        levels = self._levels.get_levels(wanted, warehouse, query.get("channel", WEB))
        return {"warehouse": warehouse, "levels": [{"sku": sku, "available": level.available}
                                                   for sku, level in zip(wanted, levels)]}

    def _preview(self, body):
        lines, channel = self._lines(body)
        return {"lines": [{"sku": sku, "note": note} for sku, note in self._checkout.preview(lines, channel)]}

    def _order(self, body):
        lines, channel = self._lines(body)
        order = body.get("order")
        if not isinstance(order, str) or not order:
            raise InvalidChange("an order needs a number")
        placed = self._checkout.place_order(order, lines, channel)
        return {"order": placed.order, "warehouse": placed.warehouse}

    @staticmethod
    def _lines(body):
        lines = body.get("lines") if isinstance(body, dict) else None
        if not isinstance(lines, list) or not lines:
            raise InvalidChange("no lines")
        out = []
        for line in lines:
            if not isinstance(line, dict) or not isinstance(line.get("sku"), str) or type(line.get("quantity")) is not int:
                raise InvalidChange("a line needs a sku and a quantity")
            out.append(OrderLine(line["sku"].upper(), line["quantity"]))
        return out, body.get("channel", WEB)
