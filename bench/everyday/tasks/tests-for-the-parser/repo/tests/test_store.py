import json
import tempfile
import unittest
from pathlib import Path

from pigeonhole.store import Store
from tests.helpers import case


class StoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "cases.json"

    def test_numbers_go_up_and_never_come_back(self):
        store = Store(self.path, following=1000)
        first = store.add(case(number=""))
        self.assertEqual(first.number, "WH-1000")
        store.drop("WH-1000")
        self.assertEqual(store.add(case(number="")).number, "WH-1001")

    def test_a_number_is_found_however_it_is_typed(self):
        store = Store(self.path, held=[case("WH-1001")])
        self.assertEqual(store.get(" wh-1001 ").number, "WH-1001")
        self.assertIsNone(store.get("WH-1002"))

    def test_cases_come_by_number_and_not_by_text(self):
        store = Store(self.path, held=[case("WH-1000"), case("WH-999")])
        self.assertEqual([one.number for one in store], ["WH-999", "WH-1000"])

    def test_what_is_saved_can_be_loaded(self):
        store = Store(self.path, 1007, [case(subject="Schlüssel für Zoë")])
        store.save()
        loaded = Store.load(self.path)
        self.assertEqual((loaded.following, list(loaded)), (1007, list(store)))
        self.assertIn("Schlüssel für Zoë", self.path.read_text(encoding="utf-8"))

    def test_saving_leaves_no_other_file(self):
        Store(self.path).save()
        self.assertEqual([path.name for path in self.path.parent.iterdir()], ["cases.json"])
        self.assertEqual(json.loads(self.path.read_text())["cases"], [])
