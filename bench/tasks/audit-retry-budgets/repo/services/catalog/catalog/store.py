"""Reads and writes the catalog tables."""
from contextlib import closing

from .models import Product, Variant


class ProductStore:
    table = "products"
    columns = ('product_id', 'sku', 'title', 'category', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, product_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT product_id, sku, title, category, status, updated_at FROM products WHERE product_id = %s", (product_id,))
            row = cur.fetchone()
        return Product(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT product_id, sku, title, category, status, updated_at FROM products WHERE status = %s ORDER BY product_id LIMIT %s",
                        (status, limit))
            return [Product(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, product):
        values = tuple(getattr(product, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO products (product_id, sku, title, category, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (product_id) DO UPDATE SET sku = EXCLUDED.sku, title = EXCLUDED.title, category = EXCLUDED.category, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return product

    def delete(self, product_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM products GROUP BY status")
            return dict(cur.fetchall())


class VariantStore:
    table = "variants"
    columns = ('variant_id', 'product_id', 'sku', 'color', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, variant_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT variant_id, product_id, sku, color, status, updated_at FROM variants WHERE variant_id = %s", (variant_id,))
            row = cur.fetchone()
        return Variant(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT variant_id, product_id, sku, color, status, updated_at FROM variants WHERE status = %s ORDER BY variant_id LIMIT %s",
                        (status, limit))
            return [Variant(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, variant):
        values = tuple(getattr(variant, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO variants (variant_id, product_id, sku, color, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (variant_id) DO UPDATE SET product_id = EXCLUDED.product_id, sku = EXCLUDED.sku, color = EXCLUDED.color, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return variant

    def delete(self, variant_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM variants WHERE variant_id = %s", (variant_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM variants GROUP BY status")
            return dict(cur.fetchall())
