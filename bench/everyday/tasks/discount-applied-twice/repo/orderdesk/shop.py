"""All that is in the data folder (docs/data-format.md)."""
import json
import os
from dataclasses import asdict, dataclass, field
from typing import Optional

from . import days
from .errors import DeskError


@dataclass
class Line:
    sku: str
    quantity: int
    unit: int
    rate: int = 0
    agreed: bool = False

    @property
    def sum(self):
        return self.unit * self.quantity


@dataclass
class Order:
    number: int
    customer: str
    placed: str
    state: str = "open"
    coupon: Optional[str] = None
    lines: list = field(default_factory=list)
    history: list = field(default_factory=list)

    def note(self, day, what):
        self.history.append({"on": day, "what": what})

    def line(self, sku):
        for line in self.lines:
            if line.sku == sku:
                return line
        return None


class Shop:
    def __init__(self, folder):
        self.folder = folder
        self.products = {row["sku"]: row for row in self._read("products.json")}
        self.customers = {row["code"]: row for row in self._read("customers.json")}
        self.coupons = {row["code"]: row for row in self._read("coupons.json")}
        self.offers = self._read("offers.json")
        self.orders = [Order(**dict(row, lines=[Line(**line) for line in row["lines"]])) for row in self._read("orders.json")]

    def _read(self, name):
        with open(self.folder / name, encoding="utf-8") as file:
            return json.load(file)

    def save(self):
        """Write the orders, one to a line, whole or not at all."""
        beside = self.folder / "orders.new"
        rows = ",\n".join(json.dumps(asdict(order), ensure_ascii=False) for order in self.orders)
        beside.write_text(f"[\n{rows}\n]\n", encoding="utf-8")
        os.replace(beside, self.folder / "orders.json")

    def product(self, sku):
        return self._named(self.products, sku, "product")

    def customer(self, code):
        return self._named(self.customers, code, "customer")

    def coupon(self, code):
        return self._named(self.coupons, code, "coupon")

    @staticmethod
    def _named(table, key, kind):
        if key.upper() not in table:
            raise DeskError(f"there is no {kind} {key}")
        return table[key.upper()]

    def order(self, number):
        for order in self.orders:
            if order.number == number:
                return order
        raise DeskError(f"there is no order {number}")

    def open_order(self, number):
        order = self.order(number)
        if order.state != "open":
            raise DeskError(f"order {number} is {order.state} already")
        return order

    def next_number(self):
        return max((order.number for order in self.orders), default=20000) + 1

    def list_price(self, sku, day):
        """What a piece costs on a day, before any discount."""
        price = days.in_force(self.product(sku)["prices"], day)
        if price is None:
            raise DeskError(f"{sku} has no price on {day}")
        return price["cents"]
