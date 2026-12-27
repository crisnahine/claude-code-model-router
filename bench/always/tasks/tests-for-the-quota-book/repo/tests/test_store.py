import datetime
import json
import tempfile
import unittest
from pathlib import Path

from quotabook import store


class Store(unittest.TestCase):
    def setUp(self):
        kept = tempfile.TemporaryDirectory()
        self.addCleanup(kept.cleanup)
        self.folder = Path(kept.name)
        (self.folder / "quotas-2026.json").write_text(json.dumps({"DM-1": {"cod": 1000}, "DM-2": {"cod": 300, "ling": 50}}), encoding="utf-8")

    def test_the_quotas(self):
        self.assertEqual(store.quotas(self.folder, 2026), {("DM-1", "cod"): 1000, ("DM-2", "cod"): 300, ("DM-2", "ling"): 50})

    def test_a_book_without_a_log(self):
        self.assertEqual(store.load(self.folder, 2026).left("DM-1", "cod"), 1000)

    def test_the_log_is_played(self):
        store.add(self.folder, 2026, do="land", day="2026-05-02", vessel="DM-1", stock="cod", kg=100, form="gutted")
        store.add(self.folder, 2026, do="swap", day="2026-05-03", giver="DM-1", taker="DM-2", stock="cod", kg=200)
        store.add(self.folder, 2026, do="close", day="2026-06-30", stock="ling")
        book = store.load(self.folder, 2026)
        self.assertEqual((book.left("DM-1", "cod"), book.left("DM-2", "cod")), (683, 500))
        self.assertEqual([entry.day for entry in book.entries()], [datetime.date(2026, 5, 2)])
