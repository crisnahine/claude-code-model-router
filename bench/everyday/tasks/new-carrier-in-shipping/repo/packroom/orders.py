"""Orders as the packing table hands them over, a JSON list, and the shipments in them. docs/architecture.md has the form."""
import json
from dataclasses import dataclass
from datetime import date

from packroom import money
from packroom.parcels import Parcel, Shipment


@dataclass(frozen=True)
class Order:
    number: str
    name: str
    street: str
    town: str
    shipment: Shipment


def read(path):
    with open(path, encoding="utf-8") as f:
        return [order(data) for data in json.load(f)]


def order(data):
    to = data["to"]
    parcels = tuple(Parcel(row["weight_g"], *row["sides_cm"]) for row in data["parcels"])
    shipment = Shipment(ship_date=date.fromisoformat(data["ship_date"]), country=to["country"], postcode=to["postcode"],
                        parcels=parcels, options=frozenset(data.get("options", [])),
                        contents=frozenset(data.get("contents", [])), value_cents=money.from_euros(data.get("value", "0")))
    return Order(data["order"], to["name"], to["street"], to["town"], shipment)
