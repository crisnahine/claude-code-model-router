"""Reads and writes the inventory tables."""
from contextlib import closing

from .models import Stock, Transfer


class StockStore:
    table = "stocks"
    columns = ('stock_id', 'sku', 'warehouse', 'quantity', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, stock_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT stock_id, sku, warehouse, quantity, status, updated_at FROM stocks WHERE stock_id = %s", (stock_id,))
            row = cur.fetchone()
        return Stock(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT stock_id, sku, warehouse, quantity, status, updated_at FROM stocks WHERE status = %s ORDER BY stock_id LIMIT %s",
                        (status, limit))
            return [Stock(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, stock):
        values = tuple(getattr(stock, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO stocks (stock_id, sku, warehouse, quantity, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (stock_id) DO UPDATE SET sku = EXCLUDED.sku, warehouse = EXCLUDED.warehouse, quantity = EXCLUDED.quantity, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return stock

    def delete(self, stock_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM stocks WHERE stock_id = %s", (stock_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM stocks GROUP BY status")
            return dict(cur.fetchall())


class TransferStore:
    table = "transfers"
    columns = ('transfer_id', 'sku', 'source', 'quantity', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, transfer_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT transfer_id, sku, source, quantity, status, updated_at FROM transfers WHERE transfer_id = %s", (transfer_id,))
            row = cur.fetchone()
        return Transfer(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT transfer_id, sku, source, quantity, status, updated_at FROM transfers WHERE status = %s ORDER BY transfer_id LIMIT %s",
                        (status, limit))
            return [Transfer(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, transfer):
        values = tuple(getattr(transfer, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO transfers (transfer_id, sku, source, quantity, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (transfer_id) DO UPDATE SET sku = EXCLUDED.sku, source = EXCLUDED.source, quantity = EXCLUDED.quantity, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return transfer

    def delete(self, transfer_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM transfers WHERE transfer_id = %s", (transfer_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM transfers GROUP BY status")
            return dict(cur.fetchall())
