"""Orders of day tickets."""
import datetime

from lido.errors import Conflict, InvalidRequest, NotFound, PaymentUncertain
from lido.services import mail


def create(app, customer_id: int, lines: list) -> dict:
    """An open order. Prices are those of today, and hold until the order expires."""
    prices = app.settings["shop"]["tickets"]
    if not isinstance(lines, list) or not lines:
        raise InvalidRequest("an order needs lines")
    total = count = 0
    for line in lines:
        if line.get("ticket") not in prices or not isinstance(line.get("quantity"), int) or line["quantity"] < 1:
            raise InvalidRequest(f"a line we can't read: {line!r}")
        try:
            datetime.date.fromisoformat(line.get("day", ""))
        except (TypeError, ValueError):
            raise InvalidRequest(f"no such day: {line.get('day')!r}") from None
        total += prices[line["ticket"]] * line["quantity"]
        count += line["quantity"]
    if count > app.settings["shop"]["max_tickets_per_order"]:
        raise InvalidRequest(f"{count} tickets in one order")
    with app.db.transaction() as tx:
        order_id = tx.insert("orders", status="open", customer_id=customer_id, lines=lines, total=total,
                             created_at=app.clock.now())
        return tx.get("orders", order_id)


def find(app, order_id: int, customer_id: int) -> dict:
    with app.db.transaction() as tx:
        return _own(tx, order_id, customer_id)


def pay(app, order_id: int, customer_id: int, card_token: str) -> dict:
    """Pay an open order and issue its tickets."""
    if not card_token:
        raise InvalidRequest("no card")
    try:
        with app.db.transaction() as tx:
            order = _own(tx, order_id, customer_id)
            if order["status"] != "open":
                raise Conflict(f"order {order_id} is {order['status']}")
            tx.update("orders", order_id, status="paying")
            for line in order["lines"]:
                for _ in range(line["quantity"]):
                    tx.insert("tickets", status="issued", order_id=order_id, kind=line["ticket"], day=line["day"])
            payment = app.payments.sale("order", order["total"], card_token, order_id)
            tx.update("orders", order_id, status="paid", payment_id=payment.id, paid_at=app.clock.now())
            customer = tx.get("customers", customer_id)
            mail.queue(tx, "order_receipt", customer["email"], order=order_id, total=order["total"])
            return tx.get("orders", order_id)
    except PaymentUncertain as exc:
        with app.db.transaction() as tx:
            tx.update("orders", order_id, status="in_review", payment_id=exc.payment_id)
        raise


def settle(app, order_id: int, paid: bool) -> None:
    """End the review of an order, once we know what became of its payment."""
    with app.db.transaction() as tx:
        order = tx.get("orders", order_id)
        if order["status"] != "in_review":
            return
        if not paid:
            tx.update("orders", order_id, status="open", payment_id=None)
            return
        for line in order["lines"]:
            for _ in range(line["quantity"]):
                tx.insert("tickets", status="issued", order_id=order_id, kind=line["ticket"], day=line["day"])
        tx.update("orders", order_id, status="paid", paid_at=app.clock.now())
        customer = tx.get("customers", order["customer_id"])
        mail.queue(tx, "order_receipt", customer["email"], order=order_id, total=order["total"])


def _own(tx, order_id: int, customer_id: int) -> dict:
    order = tx.get("orders", order_id)
    if order["customer_id"] != customer_id:
        raise NotFound(f"order {order_id} isn't theirs")
    return order
