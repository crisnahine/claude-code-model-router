"""The stock page of the back office, where staff look an item up and correct its count."""
from stockroom.models import CHANNELS


class StockPage:
    def __init__(self, levels, service, repository, settings):
        self._levels = levels
        self._service = service
        self._repository = repository
        self._settings = settings

    def show(self, sku):
        """Everything about one SKU: a row for each warehouse, and the last movements."""
        rows = []
        for warehouse in self._settings.warehouses:
            levels = [self._levels.get_level(sku, warehouse, channel, fresh=True) for channel in CHANNELS]
            rows.append({"warehouse": warehouse, "on_hand": levels[0].on_hand, "reserved": levels[0].reserved,
                         "available": {level.channel: level.available for level in levels}})
        with self._repository.snapshot() as view:
            item = view.item(sku)
            movements = view.movements(sku, 20)
            kits = view.kits_with(sku)
        return {"sku": sku, "name": item.name, "supplier": item.supplier, "kits": list(kits), "warehouses": rows,
                "movements": [{"at": at, "warehouse": warehouse, "delta": delta, "reason": reason}
                              for at, warehouse, delta, reason in movements]}

    def correct(self, sku, warehouse, delta, reason, user):
        """Books a correction, and gives the page as it is after it."""
        self._service.adjust(sku, warehouse, delta, f"{reason} ({user})")
        return self.show(sku)
