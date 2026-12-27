import sqlite3

from tests.support import DeskTest


class Lists(DeskTest):
    def test_branches(self):
        self.assertEqual(self.do("branches").splitlines(),
                         ["HOL  Hollin Bank  Tue Wed Fri Sat", "SKE  Skelbeck  Mon Thu Fri", "TAR  Tarnbeck  Mon Tue Wed Thu Fri Sat"])

    def test_stock(self):
        self.do("add-copy", "T3", "book", "SKE", "Title of T3")
        self.assertEqual(self.do("stock").splitlines(), ["HOL  Hollin Bank  0", "SKE  Skelbeck  1", "TAR  Tarnbeck  5"])
        self.refused("add-copy", "T3", "book", "SKE", "Title of T3")
        self.refused("add-copy", "T4", "scroll", "SKE", "Title of T4")

    def test_year(self):
        self.do("lend", "T1", "R1", "--at", "HOL", "--on", "2026-12-30")
        self.do("lend", "T2", "R1", "--at", "HOL", "--on", "2027-01-05")
        self.assertEqual(self.do("year", "2027").splitlines()[:3], ["Hollin Bank  1", "Skelbeck  0", "Tarnbeck  0"])

    def test_every_step_of_the_schema_ran(self):
        conn = sqlite3.connect(self.db)
        self.addCleanup(conn.close)
        self.assertGreaterEqual(conn.execute("PRAGMA user_version").fetchone()[0], 3)
        self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
