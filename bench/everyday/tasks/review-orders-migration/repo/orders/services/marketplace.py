"""Orders that the marketplaces send. A file has one row per line of an order, and the rows of an order follow each
other. A marketplace sends an order again until we confirm it, so the same order can come twice."""
import csv
from decimal import Decimal
from itertools import groupby
from typing import Dict, Iterable, List, TextIO, Tuple

from orders import money
from orders.app import App
from orders.model import Address, Line, NewOrder

CHANNELS = ("harbourmart", "plinthly")


def _order(channel: str, ref: str, rows: List[Dict[str, str]]) -> NewOrder:
    first = rows[0]
    currency = first["currency"]
    return NewOrder(
        currency=currency,
        lines=[Line(sku=r["sku"], quantity=int(r["quantity"]),
                    unit_price_minor=money.to_minor(Decimal(r["unit_price"]), currency),
                    vat_rate=Decimal(r["vat_rate"])) for r in rows],
        shipping=Address(name=first["name"], company=first["company"] or None, street=first["street"],
                         postcode=first["postcode"], city=first["city"], country=first["country"]),
        channel=channel,
        external_ref=ref,
        state="paid",  # the marketplace collects the money
    )


def read_file(channel: str, handle: TextIO) -> List[NewOrder]:
    if channel not in CHANNELS:
        raise ValueError(f"unknown channel {channel!r}")
    return [_order(channel, ref, list(rows)) for ref, rows in groupby(csv.DictReader(handle), lambda r: r["ref"])]


def store(app: App, orders: Iterable[NewOrder]) -> Tuple[int, int]:
    """Stores the orders, each in its own transaction. Gives how many were new and how many we had already."""
    new = known = 0
    for order in orders:
        with app.db.transaction() as cur:
            if app.writer.insert(cur, order, skip_known=True) is None:
                known += 1
            else:
                new += 1
    return new, known
