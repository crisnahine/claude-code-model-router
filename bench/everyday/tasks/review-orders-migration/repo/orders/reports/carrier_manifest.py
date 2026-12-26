"""The parcels that wait for a carrier: one label for each order that the warehouse is packing."""
from dataclasses import dataclass
from typing import List, Optional

from orders.app import App
from orders.services.shipping import carrier_for

OLD = """
SELECT o.number, o.ship_name AS name, o.ship_company AS company, o.ship_street AS street,
       o.ship_postcode AS postcode, o.ship_city AS city, o.ship_country AS country,
       (SELECT SUM(l.quantity * p.weight_grams)
          FROM order_lines l JOIN products p ON p.sku = l.sku
         WHERE l.order_id = o.id) AS grams
  FROM orders o
 WHERE o.status = 'picking'
 ORDER BY o.number
"""
NEW = """
SELECT o.number, a.name, a.company, a.street, a.postcode, a.city, a.country,
       (SELECT SUM(l.quantity * p.weight_grams)
          FROM order_lines l JOIN products p ON p.sku = l.sku
         WHERE l.order_id = o.id) AS grams
  FROM orders o
  JOIN order_addresses a ON a.order_id = o.id
 WHERE o.state = 'packing'
 ORDER BY o.number
"""


@dataclass(frozen=True)
class Label:
    number: str
    name: str
    company: Optional[str]
    street: str
    postcode: str
    city: str
    country: str
    grams: int


def labels(app: App, carrier: str) -> List[Label]:
    with app.db.transaction() as cur:
        cur.execute(NEW if app.stage.reads_new else OLD)
        rows = cur.fetchall()
    return [Label(**{**row, "grams": int(row["grams"])}) for row in rows if carrier_for(row["country"]) == carrier]
