"""Reads and writes the coupons tables."""
from contextlib import closing

from .models import Coupon, Redemption


class CouponStore:
    table = "coupons"
    columns = ('coupon_id', 'code', 'percent_off', 'max_uses', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, coupon_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT coupon_id, code, percent_off, max_uses, status, updated_at FROM coupons WHERE coupon_id = %s", (coupon_id,))
            row = cur.fetchone()
        return Coupon(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT coupon_id, code, percent_off, max_uses, status, updated_at FROM coupons WHERE status = %s ORDER BY coupon_id LIMIT %s",
                        (status, limit))
            return [Coupon(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, coupon):
        values = tuple(getattr(coupon, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO coupons (coupon_id, code, percent_off, max_uses, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (coupon_id) DO UPDATE SET code = EXCLUDED.code, percent_off = EXCLUDED.percent_off, max_uses = EXCLUDED.max_uses, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return coupon

    def delete(self, coupon_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM coupons WHERE coupon_id = %s", (coupon_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM coupons GROUP BY status")
            return dict(cur.fetchall())


class RedemptionStore:
    table = "redemptions"
    columns = ('redemption_id', 'coupon_id', 'order_id', 'customer_id', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, redemption_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT redemption_id, coupon_id, order_id, customer_id, status, updated_at FROM redemptions WHERE redemption_id = %s", (redemption_id,))
            row = cur.fetchone()
        return Redemption(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT redemption_id, coupon_id, order_id, customer_id, status, updated_at FROM redemptions WHERE status = %s ORDER BY redemption_id LIMIT %s",
                        (status, limit))
            return [Redemption(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, redemption):
        values = tuple(getattr(redemption, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO redemptions (redemption_id, coupon_id, order_id, customer_id, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (redemption_id) DO UPDATE SET coupon_id = EXCLUDED.coupon_id, order_id = EXCLUDED.order_id, customer_id = EXCLUDED.customer_id, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return redemption

    def delete(self, redemption_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM redemptions WHERE redemption_id = %s", (redemption_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM redemptions GROUP BY status")
            return dict(cur.fetchall())
