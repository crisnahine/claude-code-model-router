"""Reads and writes the geo tables."""
from contextlib import closing

from .models import Place, Zone


class PlaceStore:
    table = "places"
    columns = ('place_id', 'name', 'country', 'postcode', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, place_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT place_id, name, country, postcode, status, updated_at FROM places WHERE place_id = %s", (place_id,))
            row = cur.fetchone()
        return Place(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT place_id, name, country, postcode, status, updated_at FROM places WHERE status = %s ORDER BY place_id LIMIT %s",
                        (status, limit))
            return [Place(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, place):
        values = tuple(getattr(place, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO places (place_id, name, country, postcode, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (place_id) DO UPDATE SET name = EXCLUDED.name, country = EXCLUDED.country, postcode = EXCLUDED.postcode, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return place

    def delete(self, place_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM places WHERE place_id = %s", (place_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM places GROUP BY status")
            return dict(cur.fetchall())


class ZoneStore:
    table = "zones"
    columns = ('zone_id', 'name', 'country', 'radius_m', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, zone_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT zone_id, name, country, radius_m, status, updated_at FROM zones WHERE zone_id = %s", (zone_id,))
            row = cur.fetchone()
        return Zone(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT zone_id, name, country, radius_m, status, updated_at FROM zones WHERE status = %s ORDER BY zone_id LIMIT %s",
                        (status, limit))
            return [Zone(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, zone):
        values = tuple(getattr(zone, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO zones (zone_id, name, country, radius_m, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (zone_id) DO UPDATE SET name = EXCLUDED.name, country = EXCLUDED.country, radius_m = EXCLUDED.radius_m, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return zone

    def delete(self, zone_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM zones WHERE zone_id = %s", (zone_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM zones GROUP BY status")
            return dict(cur.fetchall())
