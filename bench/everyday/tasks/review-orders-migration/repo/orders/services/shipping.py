"""From the warehouse to the customer's door."""
from orders.app import App
from orders.model import Order
from orders.services import locked
from orders.states import check_step

HOME = ("NL", "BE")


def carrier_for(country: str) -> str:
    """Norvane drives in the Netherlands and Belgium. Stelpost takes everything else."""
    return "norvane" if country in HOME else "stelpost"


def start_packing(app: App, number: str) -> Order:
    with app.db.transaction() as cur:
        order = locked(app, cur, number)
        check_step(number, order.state, "packing")
        app.writer.set_state(cur, order.id, "packing")
        return app.reader.by_id(cur, order.id)


def hand_over(app: App, number: str, tracking_code: str, cost_cents: int) -> Order:
    """The carrier took the parcel. The cost is what the carrier will bill us, in euro cents."""
    if cost_cents < 0:
        raise ValueError("a carrier doesn't pay us")
    with app.db.transaction() as cur:
        order = locked(app, cur, number)
        check_step(number, order.state, "shipped")
        carrier = carrier_for(order.shipping.country)
        cur.execute(
            "INSERT INTO shipments (order_id, carrier, tracking_code, handed_over_at) "
            "VALUES (%(order_id)s, %(carrier)s, %(code)s, %(now)s)",
            {"order_id": order.id, "carrier": carrier, "code": tracking_code, "now": app.clock.now()})
        app.writer.set_carrier(cur, order.id, carrier, cost_cents)
        app.writer.set_state(cur, order.id, "shipped")
        return app.reader.by_id(cur, order.id)


def confirm_delivery(app: App, number: str) -> Order:
    with app.db.transaction() as cur:
        order = locked(app, cur, number)
        check_step(number, order.state, "delivered")
        app.writer.set_state(cur, order.id, "delivered")
        return app.reader.by_id(cur, order.id)
