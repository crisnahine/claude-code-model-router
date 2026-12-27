"""The daily report: orders and refunds of one day, by currency."""
from shop import clock, money


def _orders(conn, since, until):
    rows = conn.execute(
        "SELECT o.currency, COUNT(DISTINCT o.id) AS orders, SUM(l.paid) AS goods FROM orders o"
        " JOIN order_lines l ON l.order_id = o.id"
        " WHERE o.placed_at >= ? AND o.placed_at < ? AND o.status != 'new' GROUP BY o.currency",
        (since, until),
    )
    return {row["currency"]: (row["orders"], row["goods"]) for row in rows}


def _refunds(conn, since, until):
    rows = conn.execute(
        "SELECT currency, COUNT(*) AS refunds, SUM(amount - shipping) AS goods, SUM(shipping) AS shipping FROM refunds"
        " WHERE status = 'succeeded' AND settled_at >= ? AND settled_at < ? GROUP BY currency",
        (since, until),
    )
    return {row["currency"]: (row["refunds"], row["goods"], row["shipping"]) for row in rows}


def _waiting(conn):
    rows = conn.execute(
        "SELECT currency, COUNT(*) AS waiting FROM refunds WHERE status = 'awaiting_approval' GROUP BY currency"
    )
    return {row["currency"]: row["waiting"] for row in rows}


def report(conn, day):
    since, until = clock.day_bounds(day)
    sold, refunded, waiting = _orders(conn, since, until), _refunds(conn, since, until), _waiting(conn)
    lines = [f"Daily report for {day.isoformat()}"]
    for currency in sorted(money.SYMBOLS):
        orders, goods = sold.get(currency, (0, 0))
        refunds, given_back, shipping = refunded.get(currency, (0, 0, 0))
        lines += [
            "",
            currency,
            f"  orders placed      {orders:>6}  {money.format_amount(goods, currency):>14}",
            f"  refunds succeeded  {refunds:>6}  {money.format_amount(given_back, currency):>14}",
            f"  shipping refunded          {money.format_amount(shipping, currency):>14}",
            f"  awaiting approval  {waiting.get(currency, 0):>6}",
        ]
    return "\n".join(lines) + "\n"
