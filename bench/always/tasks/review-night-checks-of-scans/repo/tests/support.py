"""A store in a folder of its own for each test."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path

from strongroom import clock, config, db, files, ingest, items
from strongroom.jobs import mirror

EVENING = dt.datetime(2026, 11, 3, 22, 10)


class StoreTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.set_config(STORE=self.folder / "store", PAUSE=0)
        clock.freeze(EVENING)
        self.addCleanup(clock.freeze, None)
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        db.migrate(self.conn)
        items.add(self.conn, "WX/7/112", "Map of the salt pans")
        items.add(self.conn, "WX/9/4", "Complaint of Miss Ardley against her employer", closed_until=2040)

    def set_config(self, **values):
        for name, value in values.items():
            self.addCleanup(setattr, config, name, getattr(config, name))
            setattr(config, name, value)

    def later(self, **time):
        clock.freeze(clock.now() + dt.timedelta(**time))

    def scan(self, reference="WX/7/112", content=b"the salt pans", mirrored=False):
        """Take in a scan. Returns its number in the table, which the paths are made of."""
        source = self.folder / "scan.tif"
        source.write_bytes(content)
        ingest.add_scan(self.conn, reference, source)
        if mirrored:
            mirror.run(self.conn)
        return self.conn.execute("SELECT MAX(id) FROM scans").fetchone()[0]

    def content(self, scan_id, place=config.VAULT):
        path = files.path_of(scan_id, place)
        return path.read_bytes() if path.exists() else None

    def damage(self, scan_id, place=config.VAULT, content=b"the salt pXns"):
        files.path_of(scan_id, place).write_bytes(content)

    def value(self, sql, *values):
        return self.conn.execute(sql, values).fetchone()[0]

    def mails(self):
        return [row["body"] for row in self.conn.execute("SELECT body FROM outbox ORDER BY id")]
