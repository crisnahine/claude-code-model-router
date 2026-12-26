"""What follows from a refund that has ended (docs/refunds.md, section 5). The caller is inside a transaction and has
set the status."""
from shop import audit, config, ledger, money, notifications, orders, people, stock
from shop.refunds import store


def succeed(conn, refund):
    ref = f"refund-{refund.id}"
    order = orders.load(conn, refund.order_id)
    ledger.post(
        conn,
        ref,
        refund.currency,
        {
            "sales:refunds": refund.amount - refund.shipping,
            "sales:shipping-refunds": refund.shipping,
            "bank:paywick": -refund.amount,
        },
    )
    if order.dispatched_at is None:
        skus = {line.id: line.sku for line in order.lines}
        for part in refund.parts:
            stock.put_back(conn, skus[part.line_id], part.quantity, ref)
    if store.units_given_back(conn, order.id) == sum(line.quantity for line in order.lines):
        orders.mark_refunded(conn, order.id)
    amount = money.format_amount(refund.amount, refund.currency)
    notifications.queue(
        conn,
        people.email_of(conn, order.customer_id),
        f"Your refund for order {order.id}",
        f"We have refunded {amount} for your order {order.id}. Your bank may need a few days to show it.",
    )
    audit.record(conn, "paywick", "refund.succeeded", ref)


def fail(conn, refund, why):
    ref = f"refund-{refund.id}"
    amount = money.format_amount(refund.amount, refund.currency)
    notifications.queue(
        conn,
        config.STAFF_MAILBOX,
        f"Refund {refund.id} for order {refund.order_id} failed",
        f"The refund of {amount} for order {refund.order_id} failed. {why}",
    )
    audit.record(conn, "paywick", "refund.failed", ref, why)
