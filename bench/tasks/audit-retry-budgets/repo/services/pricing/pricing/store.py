"""Reads and writes the pricing tables."""
from contextlib import closing

from .models import Price, Rule


class PriceStore:
    table = "prices"
    columns = ('price_id', 'sku', 'amount_cents', 'currency', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, price_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT price_id, sku, amount_cents, currency, status, updated_at FROM prices WHERE price_id = %s", (price_id,))
            row = cur.fetchone()
        return Price(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT price_id, sku, amount_cents, currency, status, updated_at FROM prices WHERE status = %s ORDER BY price_id LIMIT %s",
                        (status, limit))
            return [Price(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, price):
        values = tuple(getattr(price, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO prices (price_id, sku, amount_cents, currency, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (price_id) DO UPDATE SET sku = EXCLUDED.sku, amount_cents = EXCLUDED.amount_cents, currency = EXCLUDED.currency, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return price

    def delete(self, price_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM prices WHERE price_id = %s", (price_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM prices GROUP BY status")
            return dict(cur.fetchall())


class RuleStore:
    table = "rules"
    columns = ('rule_id', 'name', 'percent_off', 'priority', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, rule_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT rule_id, name, percent_off, priority, status, updated_at FROM rules WHERE rule_id = %s", (rule_id,))
            row = cur.fetchone()
        return Rule(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT rule_id, name, percent_off, priority, status, updated_at FROM rules WHERE status = %s ORDER BY rule_id LIMIT %s",
                        (status, limit))
            return [Rule(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, rule):
        values = tuple(getattr(rule, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO rules (rule_id, name, percent_off, priority, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (rule_id) DO UPDATE SET name = EXCLUDED.name, percent_off = EXCLUDED.percent_off, priority = EXCLUDED.priority, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return rule

    def delete(self, rule_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM rules WHERE rule_id = %s", (rule_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM rules GROUP BY status")
            return dict(cur.fetchall())
