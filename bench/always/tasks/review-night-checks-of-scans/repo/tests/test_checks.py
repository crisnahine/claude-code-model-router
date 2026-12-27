import datetime as dt

from strongroom import admin, clock, config, db, files
from strongroom.checks import schedule
from strongroom.jobs import checks
from tests.support import EVENING, StoreTest


class Schedule(StoreTest):
    def due(self):
        return [(scan["id"], scan["place"]) for scan in schedule.due(self.conn)]

    def test_never_checked_first(self):
        first = self.scan()
        checks.run(self.conn)
        self.assertEqual(self.due(), [])
        self.later(days=90)
        second = self.scan(content=b"better light")
        self.assertEqual(self.due(), [(second, "vault"), (first, "vault")])

    def test_every_ninety_days(self):
        self.scan()
        checks.run(self.conn)
        self.later(days=89)
        self.assertEqual(self.due(), [])
        self.later(days=1)
        self.assertEqual(self.due(), [(1, "vault")])

    def test_damaged_ones_every_night(self):
        self.damage(self.scan())
        checks.run(self.conn)
        self.assertEqual(self.due(), [(1, "vault")])


class Night(StoreTest):
    def results(self):
        return [tuple(r) for r in self.conn.execute("SELECT place, result FROM checks ORDER BY id")]

    def states(self):
        return dict(tuple(r) for r in self.conn.execute("SELECT place, state FROM copies"))

    def test_all_good(self):
        self.scan(mirrored=True)
        checks.run(self.conn)
        self.assertEqual(self.results(), [("vault", "good"), ("mirror", "good")])
        self.assertEqual(self.mails(), [])

    def test_altered(self):
        scan_id = self.scan(mirrored=True)
        self.damage(scan_id)
        checks.run(self.conn)
        self.assertEqual(self.content(scan_id), b"the salt pans")
        self.assertEqual([r for r in self.results() if r[0] == "vault"], [("vault", "altered"), ("vault", "good")])
        self.assertEqual([p.read_bytes() for p in files.in_quarantine(scan_id)], [b"the salt pXns"])
        self.assertEqual(self.states(), {"vault": "good", "mirror": "good"})
        self.assertIn("scan 1, vault: altered, repaired", self.mails()[0])

    def test_missing_on_the_mirror(self):
        scan_id = self.scan(mirrored=True)
        files.remove(files.path_of(scan_id, config.MIRROR))
        checks.run(self.conn)
        self.assertEqual(self.content(scan_id, config.MIRROR), b"the salt pans")
        self.assertEqual(files.in_quarantine(scan_id), [])

    def test_both_damaged(self):
        scan_id = self.scan(mirrored=True)
        self.damage(scan_id)
        self.damage(scan_id, config.MIRROR, b"thX salt pans")
        checks.run(self.conn)
        self.assertEqual(self.states(), {"vault": "damaged", "mirror": "damaged"})
        self.assertEqual(self.mails()[0].count("NOT repaired"), 2)

    def test_the_hours(self):
        self.scan()
        for hour, minute, over in ((22, 0, False), (23, 59, False), (0, 0, False), (4, 59, False), (5, 0, True), (21, 59, True)):
            self.assertEqual(checks.night_is_over(dt.datetime(2026, 11, 4, hour, minute)), over)
        clock.freeze(EVENING.replace(hour=5))
        checks.run(self.conn)
        self.assertEqual(self.results(), [])

    def test_by_hand(self):
        clock.freeze(EVENING.replace(hour=11))
        scan_id = self.scan(mirrored=True)
        self.damage(scan_id, config.MIRROR)
        self.assertEqual(admin.check_now(self.conn, "WX/7/112"), ["scan 1, vault: good", "scan 1, mirror: altered, repaired"])


class Migration(StoreTest):
    def test_copies_are_kept(self):
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        db.migrate(conn, upto=3)
        conn.execute("INSERT INTO items (reference, title) VALUES ('WX/1/1', 'Ledger')")
        conn.execute("INSERT INTO scans (item_id, number, digest, algorithm, bytes, added_at) "
                     "VALUES (1, 1, 'd', 'sha256', 5, '2026-01-01 10:00:00')")
        conn.execute("INSERT INTO copies (scan_id, place, written_at) VALUES (1, 'vault', '2026-01-01 10:00:00')")
        db.migrate(conn)
        self.assertEqual([tuple(r) for r in conn.execute("SELECT scan_id, place, written_at, state FROM copies")],
                         [(1, "vault", "2026-01-01 10:00:00", "good")])
