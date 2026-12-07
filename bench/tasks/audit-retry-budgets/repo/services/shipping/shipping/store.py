"""Reads and writes the shipping tables."""
from contextlib import closing

from .models import Shipment, Label


class ShipmentStore:
    table = "shipments"
    columns = ('shipment_id', 'order_id', 'carrier', 'weight_g', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, shipment_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT shipment_id, order_id, carrier, weight_g, status, updated_at FROM shipments WHERE shipment_id = %s", (shipment_id,))
            row = cur.fetchone()
        return Shipment(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT shipment_id, order_id, carrier, weight_g, status, updated_at FROM shipments WHERE status = %s ORDER BY shipment_id LIMIT %s",
                        (status, limit))
            return [Shipment(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, shipment):
        values = tuple(getattr(shipment, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO shipments (shipment_id, order_id, carrier, weight_g, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (shipment_id) DO UPDATE SET order_id = EXCLUDED.order_id, carrier = EXCLUDED.carrier, weight_g = EXCLUDED.weight_g, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return shipment

    def delete(self, shipment_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM shipments WHERE shipment_id = %s", (shipment_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM shipments GROUP BY status")
            return dict(cur.fetchall())


class LabelStore:
    table = "labels"
    columns = ('label_id', 'shipment_id', 'carrier', 'format', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, label_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT label_id, shipment_id, carrier, format, status, updated_at FROM labels WHERE label_id = %s", (label_id,))
            row = cur.fetchone()
        return Label(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT label_id, shipment_id, carrier, format, status, updated_at FROM labels WHERE status = %s ORDER BY label_id LIMIT %s",
                        (status, limit))
            return [Label(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, label):
        values = tuple(getattr(label, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO labels (label_id, shipment_id, carrier, format, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (label_id) DO UPDATE SET shipment_id = EXCLUDED.shipment_id, carrier = EXCLUDED.carrier, format = EXCLUDED.format, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return label

    def delete(self, label_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM labels WHERE label_id = %s", (label_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM labels GROUP BY status")
            return dict(cur.fetchall())
