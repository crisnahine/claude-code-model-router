"""Money that comes in and money that goes back. The payment provider may report the same payment more than once."""
from orders.app import App
from orders.model import Order
from orders.services import locked
from orders.states import check_step


class TooMuch(Exception):
    """More than what is left to refund."""


def record_payment(app: App, number: str, provider_ref: str, amount_minor: int) -> Order:
    """Stores a payment. One that covers the order makes it paid, a smaller one puts it on hold. A payment for an order
    that isn't waiting for one is stored, and finance looks at it."""
    with app.db.transaction() as cur:
        order = locked(app, cur, number)
        cur.execute(
            "INSERT INTO payments (order_id, provider_ref, amount_minor, received_at) "
            "VALUES (%(order_id)s, %(provider_ref)s, %(amount)s, %(now)s) "
            "ON CONFLICT (provider_ref) DO NOTHING RETURNING id",
            {"order_id": order.id, "provider_ref": provider_ref, "amount": amount_minor, "now": app.clock.now()})
        if cur.fetchone() is not None and order.state == "placed":
            app.writer.set_state(cur, order.id, "paid" if amount_minor >= order.total_minor else "on_hold")
        return app.reader.by_id(cur, order.id)


def refund(app: App, number: str, amount_minor: int) -> Order:
    """Gives money back, all of it or a part."""
    if amount_minor <= 0:
        raise ValueError("a refund must be more than nothing")
    with app.db.transaction() as cur:
        order = locked(app, cur, number)
        check_step(number, order.state, "refunded")
        if amount_minor > order.refundable_minor:
            raise TooMuch(f"order {number} has {order.refundable_minor} left to refund")
        app.writer.set_refunded(cur, order.id, order.currency, order.refunded_minor + amount_minor)
        if amount_minor == order.refundable_minor:
            app.writer.set_state(cur, order.id, "refunded")
        return app.reader.by_id(cur, order.id)
