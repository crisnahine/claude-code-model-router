"""From a basket to a reserved order."""
from collections import Counter
from dataclasses import dataclass
from typing import Tuple

from stockroom.errors import InvalidChange, LimitExceeded, NotEnoughStock
from stockroom.models import OrderLine


@dataclass(frozen=True)
class PlacedOrder:
    order: str
    warehouse: str
    lines: Tuple[OrderLine, ...]


class Checkout:
    def __init__(self, levels, service, settings):
        """`levels` answers the reading calls of the stock service, `service` takes the reservation."""
        self._levels = levels
        self._service = service
        self._settings = settings

    def preview(self, lines, channel):
        """What the basket page shows for each line: "in stock", "only N left" or "sold out"."""
        notes = []
        for line in self._merged(lines):
            available = self._levels.get_network_level(line.sku, channel).available
            if available >= line.quantity:
                notes.append((line.sku, "in stock"))
            elif available:
                notes.append((line.sku, f"only {available} left"))
            else:
                notes.append((line.sku, "sold out"))
        return notes

    def place_order(self, order, lines, channel):
        """Reserves the basket in one warehouse. Raises LimitExceeded or NotEnoughStock, and then nothing is reserved."""
        lines = self._merged(lines)
        self._check_limits(lines, channel)
        warehouse = self._choose_warehouse(lines, channel)
        self._service.reserve_order(order, warehouse, channel, lines)
        return PlacedOrder(order, warehouse, tuple(lines))

    def _merged(self, lines):
        """One line for each SKU, in the order in which the basket has them."""
        if any(line.quantity < 1 for line in lines):
            raise InvalidChange("a line without a quantity")
        wanted = Counter()
        for line in lines:
            wanted[line.sku] += line.quantity
        return [OrderLine(sku, quantity) for sku, quantity in wanted.items()]

    def _check_limits(self, lines, channel):
        """While an item is low, one customer gets a few pieces at most."""
        for line in lines:
            if line.quantity <= self._settings.low_stock_limit:
                continue
            level = self._levels.get_network_level(line.sku, channel, fresh=True)
            if level.available <= self._settings.low_stock:
                raise LimitExceeded(line.sku, self._settings.low_stock_limit)

    def _choose_warehouse(self, lines, channel):
        """The first online warehouse, in the order of the settings, that has every line."""
        short = {}
        for warehouse in self._settings.online_warehouses:
            levels = self._levels.get_levels([line.sku for line in lines], warehouse, channel)
            lacking = {line.sku: level.available for line, level in zip(lines, levels) if level.available < line.quantity}
            if not lacking:
                return warehouse
            short = short or lacking
        raise NotEnoughStock(short)
