from strongroom import config, files, withdraw
from strongroom.errors import StoreError
from strongroom.jobs import mirror, purge, runner
from tests.support import StoreTest


class Mirror(StoreTest):
    def test_new_scans(self):
        old = self.scan()
        self.later(days=4)
        new = self.scan(content=b"better light")
        mirror.run(self.conn)
        self.assertEqual((self.content(old, config.MIRROR), self.content(new, config.MIRROR)), (None, b"better light"))
        self.assertEqual(self.value("SELECT COUNT(*) FROM copies WHERE place = 'mirror'"), 1)


class Withdrawals(StoreTest):
    def setUp(self):
        super().setUp()
        self.scan_id = self.scan(mirrored=True)

    def test_at_once(self):
        withdraw.withdraw(self.conn, "WX/7/112", 1, "by order of the court")
        self.assertIsNone(self.content(self.scan_id))
        self.assertIsNotNone(self.content(self.scan_id, config.MIRROR))
        self.assertEqual(self.mails(), ["Scan 1 of WX/7/112 (Map of the salt pans) was withdrawn."])
        for number, why in ((1, "again"), (2, "no such scan")):
            with self.assertRaises(StoreError):
                withdraw.withdraw(self.conn, "WX/7/112", number, why)

    def test_after_thirty_days(self):
        withdraw.withdraw(self.conn, "WX/7/112", 1, "by order of the court")
        self.later(days=30)
        purge.run(self.conn)
        self.assertEqual(self.value("SELECT COUNT(*) FROM copies"), 2)
        self.later(days=1)
        purge.run(self.conn)
        self.assertFalse(files.path_of(self.scan_id).exists())
        self.assertEqual(self.value("SELECT COUNT(*) FROM copies"), 0)
        self.assertEqual(self.value("SELECT COUNT(*) FROM events WHERE what = 'purged'"), 1)
        purge.run(self.conn)
        self.assertEqual(self.value("SELECT COUNT(*) FROM events WHERE what = 'purged'"), 1)


class Night(StoreTest):
    def test_one_job_fails(self):
        self.scan()
        files.remove(files.path_of(1))
        self.assertEqual(runner.run(self.conn), ["mirror"])
        self.assertEqual(self.value("SELECT note FROM events WHERE what = 'job failed'"), "mirror: FileNotFoundError")
        self.assertEqual(self.value("SELECT COUNT(*) FROM events WHERE what = 'job done'"), 2)
