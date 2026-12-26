"""The JSON API (docs/api.md): orders to JSON and back, and one function for each call. Those give a status and a body; the
web framework around them does the rest."""
import re
from datetime import timezone
from decimal import Decimal
from typing import Any, Dict, Tuple

from orders import money, states
from orders.app import App, OrderNotFound
from orders.model import Address, Order
from orders.services import changes, payments
from orders.states import StepNotAllowed

ADDRESS_FIELDS = ("name", "company", "street", "postcode", "city", "country")


def address_json(address: Address) -> Dict[str, Any]:
    return {field: getattr(address, field) for field in ADDRESS_FIELDS}


def order_json(order: Order) -> Dict[str, Any]:
    def amount(minor: int) -> str:
        return money.show(minor, order.currency)

    return {
        "number": order.number,
        "channel": order.channel,
        "currency": order.currency,
        "total": amount(order.total_minor),
        "discount": amount(order.discount_minor),
        "refunded": amount(order.refunded_minor),
        "status": states.TO_STATUS[order.state],
        "status_at": order.state_changed_at.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "ship_to": address_json(order.shipping),
        "bill_to": address_json(order.billing or order.shipping),
        "lines": [{"sku": line.sku, "quantity": line.quantity, "unit_price": amount(line.unit_price_minor),
                   "vat_rate": str(line.vat_rate)} for line in order.lines],
    }


def read_amount(text: Any, currency: str) -> int:
    """Minor units from a string such as "5.00". A ValueError if it isn't an amount in this currency."""
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{1,9}(\.[0-9]{1,3})?", text):
        raise ValueError(f"{text!r} isn't an amount")
    return money.to_minor(Decimal(text), currency)


def read_address(body: Any) -> Address:
    if not isinstance(body, dict) or set(body) - set(ADDRESS_FIELDS):
        raise ValueError("an address has name, company, street, postcode, city and country")
    values = {field: body.get(field) for field in ADDRESS_FIELDS}
    if not all(isinstance(v, str) for field, v in values.items() if field != "company"):
        raise ValueError("every part of an address but the company is needed")
    if values["company"] is not None and not isinstance(values["company"], str):
        raise ValueError("the company is a string or null")
    return Address(**values)


Answer = Tuple[int, Dict[str, Any]]


def _error(status: int, text: str) -> Answer:
    return status, {"error": text}


def get_order(app: App, number: str) -> Answer:
    with app.db.transaction() as cur:
        order = app.reader.by_number(cur, number)
    return (200, order_json(order)) if order else _error(404, "no such order")


def cancel_order(app: App, number: str) -> Answer:
    try:
        return 200, order_json(changes.cancel(app, number))
    except OrderNotFound:
        return _error(404, "no such order")
    except StepNotAllowed as problem:
        return _error(409, str(problem))


def refund_order(app: App, number: str, body: Any) -> Answer:
    with app.db.transaction() as cur:
        order = app.reader.by_number(cur, number)
    if order is None:
        return _error(404, "no such order")
    try:
        amount = read_amount(body.get("amount") if isinstance(body, dict) else None, order.currency)
        return 200, order_json(payments.refund(app, number, amount))
    except ValueError as problem:
        return _error(400, str(problem))
    except (StepNotAllowed, payments.TooMuch) as problem:
        return _error(409, str(problem))


def put_address(app: App, number: str, kind: str, body: Any) -> Answer:
    try:
        return 200, order_json(changes.change_address(app, number, kind, read_address(body)))
    except ValueError as problem:
        return _error(400, str(problem))
    except OrderNotFound:
        return _error(404, "no such order")
    except changes.TooLate as problem:
        return _error(409, str(problem))
