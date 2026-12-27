import tempfile
import unittest
from pathlib import Path

from swellbook import passes
from swellbook.errors import SwellbookError


class Passes(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pass.txt"
            path.write_text(text)
            return passes.read(path)

    def test_a_pass(self):
        found = self.read("# NOR-3, dish 2\nreceived 2026-08-14T09:41:00Z\nclock TN1 7 95\nTN1 7 2026-08-14T09:21:35Z 1.4 9.8 1016.2\n")
        self.assertEqual(found, ([("TN1", 7, 95)], [("TN1", 7, 1786699295, 14, 98, 10162)]))

    def test_a_damaged_line(self):
        for line in ("TN1 7 2026-08-14T09:21:35Z 1.4 9.8", "TN1 7 2026-08-14T09:21:35Z 1.4 9.8 1016", "TN1 x 2026-08-14T09:21:35Z 1.4 9.8 1016.2"):
            with self.assertRaisesRegex(SwellbookError, "pass.txt, line 1: "):
                self.read(line)
