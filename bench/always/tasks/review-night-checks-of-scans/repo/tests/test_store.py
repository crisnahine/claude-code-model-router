import hashlib

from strongroom import deliver, ingest, items
from strongroom.errors import Closed, Damaged, StoreError
from tests.support import StoreTest


class TakingIn(StoreTest):
    def test_a_scan(self):
        first, second = self.scan(), self.scan(content=b"better light")
        self.assertEqual((self.content(first), self.content(second)), (b"the salt pans", b"better light"))
        rows = self.conn.execute("SELECT number, digest, algorithm, bytes FROM scans ORDER BY id").fetchall()
        self.assertEqual([tuple(r) for r in rows], [(1, hashlib.sha256(b"the salt pans").hexdigest(), "sha256", 13),
                                                    (2, hashlib.sha256(b"better light").hexdigest(), "sha256", 12)])
        self.assertEqual(self.value("SELECT COUNT(*) FROM copies WHERE place = 'vault'"), 2)

    def test_refused(self):
        (self.folder / "empty.tif").write_bytes(b"")
        for reference, name in (("WX/7/112", "empty.tif"), ("WX/7/112", "nothing.tif"), ("WX/1/1", "empty.tif")):
            with self.assertRaises(StoreError):
                ingest.add_scan(self.conn, reference, self.folder / name)
        self.assertEqual(self.value("SELECT COUNT(*) FROM scans"), 0)


class HandingOut(StoreTest):
    def test_the_newest(self):
        self.scan()
        self.scan(content=b"better light")
        path = deliver.deliver(self.conn, "WX/7/112", self.folder)
        self.assertEqual((path.name, path.read_bytes()), ("WX-7-112-2.tif", b"better light"))

    def test_closed(self):
        self.scan("WX/9/4")
        with self.assertRaises(Closed):
            deliver.deliver(self.conn, "WX/9/4", self.folder)
        self.assertTrue(deliver.deliver(self.conn, "WX/9/4", self.folder, archivist=True).exists())

    def test_damaged(self):
        self.damage(self.scan())
        with self.assertRaises(Damaged):
            deliver.deliver(self.conn, "WX/7/112", self.folder)

    def test_from_the_mirror(self):
        scan_id = self.scan(mirrored=True)
        self.damage(scan_id)
        self.assertEqual(deliver.deliver(self.conn, "WX/7/112", self.folder).read_bytes(), b"the salt pans")
        self.assertEqual(self.value("SELECT state FROM copies WHERE place = 'vault'"), "damaged")

    def test_label(self):
        self.assertEqual(items.label(items.get(self.conn, "WX/7/112")), "WX/7/112 (Map of the salt pans)")
        self.assertEqual(items.label(items.get(self.conn, "WX/9/4")), "WX/9/4")
