import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import migrate  # noqa: E402


class Pending(unittest.TestCase):
    def setUp(self):
        self.all = [migrate.read(path) for path in (ROOT / "migrations").glob("*.sql")]

    def test_numbers_are_used_once(self):
        numbers = [m.number for m in self.all]
        self.assertEqual(len(numbers), len(set(numbers)))

    def test_runs_what_is_new_in_order(self):
        waiting = migrate.pending(self.all, {40}, "expand")
        self.assertEqual([m.number for m in waiting], [41, 42, 43, 44])

    def test_catches_up_with_earlier_stages(self):
        waiting = migrate.pending(self.all, {40, 41, 42, 43}, "switch")
        self.assertEqual([m.number for m in waiting], [44, 45, 46])


if __name__ == "__main__":
    unittest.main()
