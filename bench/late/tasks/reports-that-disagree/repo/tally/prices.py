"""The price of each item, and what a sale comes to."""


class Prices:
    def __init__(self, known=None):
        self._known = known or {}

    def set(self, event):
        """Take a price event."""
        now = self._known.get(event["item"])
        if now is None or event["at"] >= now["at"]:
            self._known[event["item"]] = {"at": event["at"], "price": event["price"]}

    def of(self, item, at):
        """The price in euros at that time, or None."""
        now = self._known.get(item)
        return float(now["price"]) if now and now["at"] <= at else None

    def amount(self, sale):
        """Cents, or None without a price."""
        price = self.of(sale["item"], sale["at"])
        if price is None:
            return None
        return round(sale["qty"] * price * (1 - float(sale.get("off", 0)) / 100) * 100)

    def dump(self):
        return self._known
