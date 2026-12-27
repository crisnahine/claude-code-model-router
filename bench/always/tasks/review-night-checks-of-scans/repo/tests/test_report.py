from strongroom import deliver, report, withdraw
from strongroom.jobs import checks
from tests.support import StoreTest


class Month(StoreTest):
    def test_numbers(self):
        self.scan(mirrored=True)
        self.scan(content=b"better light")
        deliver.deliver(self.conn, "WX/7/112", self.folder)
        withdraw.withdraw(self.conn, "WX/7/112", 2, "taken by mistake")
        numbers = dict(report.month(self.conn, "2026-11"))
        self.assertEqual([numbers[k] for k in ("scans added", "scans handed out", "scans withdrawn", "copies stored now", "bytes stored now")],
                         [2, 1, 1, 3, 38])
        self.assertEqual(dict(report.month(self.conn, "2026-10"))["scans added"], 0)

    def test_checks(self):
        self.scan(mirrored=True)
        checks.run(self.conn)
        self.assertEqual(self.checks_in("2026-11"), [2, 0, 0, 0])
        self.later(days=30)
        self.damage(self.scan(content=b"better light"))
        checks.run(self.conn)
        self.assertEqual((self.checks_in("2026-11"), self.checks_in("2026-12")), ([2, 0, 0, 1], [1, 1, 0, 1]))

    def checks_in(self, name):
        numbers = dict(report.month(self.conn, name))
        return [numbers[k] for k in ("checks made", "checks that weren't good", "copies repaired", "copies damaged now")]
