"""A small library in memory for the tests."""
import unittest

from stacks import db

DAY = "2026-10-01"


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)

    def title(self, title="The Salt Harbour", call_number="F PEL", keep=0):
        return self.conn.execute(
            "INSERT INTO titles (call_number, author, title, keep) VALUES (?, 'Pellworth, Ismay', ?, ?)",
            (call_number, title, keep),
        ).lastrowid

    def copy(self, title_id, barcode, branch="MIL", bought_on="2012-03-01", status="on shelf"):
        return self.conn.execute(
            "INSERT INTO copies (barcode, title_id, branch, bought_on, status) VALUES (?, ?, ?, ?, ?)",
            (barcode, title_id, branch, bought_on, status),
        ).lastrowid

    def loan(self, copy_id, lent_on, branch="MIL", returned_on="same"):
        self.conn.execute(
            "INSERT INTO loans (copy_id, reader, branch, lent_on, due_on, returned_on) VALUES (?, 'R401', ?, ?, ?, ?)",
            (copy_id, branch, lent_on, lent_on, lent_on if returned_on == "same" else returned_on),
        )

    def status(self, barcode):
        return self.conn.execute("SELECT status FROM copies WHERE barcode = ?", (barcode,)).fetchone()[0]
