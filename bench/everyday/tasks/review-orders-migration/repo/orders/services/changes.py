"""What a person changes: an order is stopped, goes on or ends, or gets another address before the parcel leaves."""
from orders.app import App
from orders.model import Address, Order
from orders.services import locked
from orders.states import check_step

CHANGEABLE = frozenset({"placed", "paid", "on_hold", "packing"})


class TooLate(Exception):
    pass


def _move(app: App, number: str, state: str, note: str = "") -> Order:
    with app.db.transaction() as cur:
        order = locked(app, cur, number)
        check_step(number, order.state, state)
        app.writer.set_state(cur, order.id, state)
        if note:
            cur.execute("UPDATE orders SET note = %(note)s WHERE id = %(id)s", {"note": note, "id": order.id})
        return app.reader.by_id(cur, order.id)


def put_on_hold(app: App, number: str, reason: str) -> Order:
    return _move(app, number, "on_hold", reason)


def release(app: App, number: str) -> Order:
    return _move(app, number, "paid")


def cancel(app: App, number: str) -> Order:
    return _move(app, number, "cancelled")


def change_address(app: App, number: str, kind: str, address: Address) -> Order:
    if kind not in ("shipping", "billing"):
        raise ValueError(f"unknown kind of address {kind!r}")
    if not all((address.name, address.street, address.postcode, address.city)) or len(address.country) != 2:
        raise ValueError("an address needs a name, street, postcode, city and a country of two letters")
    with app.db.transaction() as cur:
        order = locked(app, cur, number)
        if order.state not in CHANGEABLE:
            raise TooLate(f"order {number} is {order.state}")
        app.writer.set_address(cur, order.id, kind, address)
        return app.reader.by_id(cur, order.id)
