"""Reads and writes the delivery tables."""
from contextlib import closing

from .models import Slot, Route


class SlotStore:
    table = "slots"
    columns = ('slot_id', 'depot_id', 'starts_at', 'capacity', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, slot_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT slot_id, depot_id, starts_at, capacity, status, updated_at FROM slots WHERE slot_id = %s", (slot_id,))
            row = cur.fetchone()
        return Slot(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT slot_id, depot_id, starts_at, capacity, status, updated_at FROM slots WHERE status = %s ORDER BY slot_id LIMIT %s",
                        (status, limit))
            return [Slot(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, slot):
        values = tuple(getattr(slot, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO slots (slot_id, depot_id, starts_at, capacity, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (slot_id) DO UPDATE SET depot_id = EXCLUDED.depot_id, starts_at = EXCLUDED.starts_at, capacity = EXCLUDED.capacity, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return slot

    def delete(self, slot_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM slots WHERE slot_id = %s", (slot_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM slots GROUP BY status")
            return dict(cur.fetchall())


class RouteStore:
    table = "routes"
    columns = ('route_id', 'depot_id', 'driver_id', 'stops', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, route_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT route_id, depot_id, driver_id, stops, status, updated_at FROM routes WHERE route_id = %s", (route_id,))
            row = cur.fetchone()
        return Route(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT route_id, depot_id, driver_id, stops, status, updated_at FROM routes WHERE status = %s ORDER BY route_id LIMIT %s",
                        (status, limit))
            return [Route(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, route):
        values = tuple(getattr(route, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO routes (route_id, depot_id, driver_id, stops, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (route_id) DO UPDATE SET depot_id = EXCLUDED.depot_id, driver_id = EXCLUDED.driver_id, stops = EXCLUDED.stops, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return route

    def delete(self, route_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM routes WHERE route_id = %s", (route_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM routes GROUP BY status")
            return dict(cur.fetchall())
