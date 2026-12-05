"""Reads and writes the media tables."""
from contextlib import closing

from .models import Asset, Album


class AssetStore:
    table = "assets"
    columns = ('asset_id', 'owner_id', 'mime_type', 'size_bytes', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, asset_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT asset_id, owner_id, mime_type, size_bytes, status, updated_at FROM assets WHERE asset_id = %s", (asset_id,))
            row = cur.fetchone()
        return Asset(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT asset_id, owner_id, mime_type, size_bytes, status, updated_at FROM assets WHERE status = %s ORDER BY asset_id LIMIT %s",
                        (status, limit))
            return [Asset(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, asset):
        values = tuple(getattr(asset, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO assets (asset_id, owner_id, mime_type, size_bytes, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (asset_id) DO UPDATE SET owner_id = EXCLUDED.owner_id, mime_type = EXCLUDED.mime_type, size_bytes = EXCLUDED.size_bytes, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return asset

    def delete(self, asset_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM assets WHERE asset_id = %s", (asset_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM assets GROUP BY status")
            return dict(cur.fetchall())


class AlbumStore:
    table = "albums"
    columns = ('album_id', 'owner_id', 'title', 'assets', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, album_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT album_id, owner_id, title, assets, status, updated_at FROM albums WHERE album_id = %s", (album_id,))
            row = cur.fetchone()
        return Album(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT album_id, owner_id, title, assets, status, updated_at FROM albums WHERE status = %s ORDER BY album_id LIMIT %s",
                        (status, limit))
            return [Album(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, album):
        values = tuple(getattr(album, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO albums (album_id, owner_id, title, assets, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (album_id) DO UPDATE SET owner_id = EXCLUDED.owner_id, title = EXCLUDED.title, assets = EXCLUDED.assets, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return album

    def delete(self, album_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM albums WHERE album_id = %s", (album_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM albums GROUP BY status")
            return dict(cur.fetchall())
