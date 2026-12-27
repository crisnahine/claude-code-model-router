import tempfile
import unittest
from pathlib import Path

from ropeyard.journal import Journal


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.journal = Journal(Path(folder.name) / "journal")

    def test_an_entry_is_filed_where_it_happened(self):
        self.assertEqual(self.journal.append({"at": "2026-12-02T10:00", "kind": "note"}), 1)
        self.assertEqual(self.journal.append({"at": "2026-11-20T10:00", "kind": "note"}), 2)
        self.assertEqual(self.journal.months(), ["2026-11", "2026-12"])
        self.assertEqual([entry["seq"] for entry in self.journal.all()], [2, 1])

    def test_a_month_comes_in_the_order_of_time(self):
        for at in ("2026-12-09T10:00", "2026-12-02T10:00", "2026-12-09T10:00"):
            self.journal.append({"at": at, "kind": "note"})
        self.assertEqual([entry["seq"] for entry in self.journal.read("2026-12")], [2, 1, 3])


if __name__ == "__main__":
    unittest.main()
