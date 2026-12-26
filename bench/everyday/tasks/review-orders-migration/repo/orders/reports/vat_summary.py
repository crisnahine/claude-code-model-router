"""What we sold by country and VAT rate, for the return of a quarter. Amounts include VAT, before the discount."""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import List

from orders import money
from orders.app import App
from orders.clock import shop_day

OLD = """
SELECT o.ship_country AS country, o.currency, l.vat_rate, SUM(l.quantity * l.unit_price) AS gross
  FROM orders o
  JOIN order_lines l ON l.order_id = o.id
 WHERE o.created_at >= %(start)s AND o.created_at < %(end)s AND o.status IN ('sent', 'done')
 GROUP BY o.ship_country, o.currency, l.vat_rate
 ORDER BY o.ship_country, o.currency, l.vat_rate
"""
NEW = """
SELECT a.country, o.currency, l.vat_rate, SUM(l.quantity * l.unit_price_minor) AS gross
  FROM orders o
  JOIN order_addresses a ON a.order_id = o.id AND a.kind = 'shipping'
  JOIN order_lines l ON l.order_id = o.id
 WHERE o.created_at >= %(start)s AND o.created_at < %(end)s AND o.state IN ('shipped', 'delivered')
 GROUP BY a.country, o.currency, l.vat_rate
 ORDER BY a.country, o.currency, l.vat_rate
"""


@dataclass(frozen=True)
class VatRow:
    country: str
    currency: str
    vat_rate: Decimal
    gross_minor: int


def vat_summary(app: App, first: date, last: date) -> List[VatRow]:
    """For the days from first to last, both included."""
    span = {"start": shop_day(first)[0], "end": shop_day(last)[1]}
    with app.db.transaction() as cur:
        cur.execute(NEW if app.stage.reads_new else OLD, span)
        rows = cur.fetchall()
    return [VatRow(r["country"], r["currency"], r["vat_rate"],
                   int(r["gross"]) if app.stage.reads_new else money.to_minor(r["gross"], r["currency"]))
            for r in rows]


def quarter(year: int, number: int) -> tuple:
    """The first and the last day of a quarter."""
    first = date(year, 3 * number - 2, 1)
    after = date(year + number // 4, 3 * number % 12 + 1, 1)
    return first, after - timedelta(days=1)
