import tempfile
import unittest

from coldbook.backends import FolderBackend, MemoryBackend, open_backend
from coldbook.store import Store
from tests.helpers import backend, store


class Backend(unittest.TestCase):
    def test_read_gives_rows_in_the_order_of_their_ids(self):
        self.assertEqual(["C001", "C003"], [row["id"] for row in backend().read("customers", ["C003", "C001", "C003"])])

    def test_a_hundred_ids_at_the_most(self):
        with self.assertRaises(ValueError):
            backend().read("customers", [f"C{n:03}" for n in range(101)])

    def test_scan_goes_by_the_index_then_the_id(self):
        rows, after = backend().scan("moves", "day", "2026-11-03", "2026-11-05")
        self.assertEqual((["M001", "M005", "M002"], None), ([row["id"] for row in rows], after))

    def test_pages(self):
        rows, after = backend().scan("moves", "id", limit=2)
        self.assertEqual(["M001", "M002"], [row["id"] for row in rows])
        rows, after = backend().scan("moves", "id", limit=3, after=after)
        self.assertEqual((["M003", "M004", "M005"], None), ([row["id"] for row in rows], after))

    def test_only_an_index_can_be_scanned(self):
        with self.assertRaises(ValueError):
            backend().scan("moves", "door", 1, 1)

    def test_calls_are_counted(self):
        rows = backend()
        rows.read("moves", ["M001"])
        rows.scan("moves", "day")
        self.assertEqual(2, rows.calls)


class Wrapper(unittest.TestCase):
    def test_read(self):
        self.assertEqual("Labels", store().read("services", "label")["name"])
        self.assertIsNone(store().read("services", "polish"))

    def test_read_many(self):
        found = store().read_many("customers", ["C002", "C001", "C002"])
        self.assertEqual({"C001": "Aldermoor Fisheries", "C002": "Brannagh Dairies"},
                         {row_id: row["name"] for row_id, row in found.items()})

    def test_scan(self):
        self.assertEqual(["K001", "K002"], [row["id"] for row in store().scan("credits", "month", "2026-11", "2026-11")])
        self.assertEqual([], store().scan("credits", "month", "2026-12", "2026-12"))


class Folder(unittest.TestCase):
    def test_what_is_put_is_there_the_next_time(self):
        with tempfile.TemporaryDirectory() as folder:
            Store(FolderBackend(folder)).put("jobs", {"id": "J9", "day": "2026-11-04", "quantity": 7, "note": 'tall, "blue"'})
            row = Store(open_backend(folder)).read("jobs", "J9")
        self.assertEqual(("2026-11-04", 7, 'tall, "blue"', None), (row["day"], row["quantity"], row["note"], row["site"]))

    def test_no_such_folder(self):
        with self.assertRaises(ValueError):
            open_backend("/no/such/folder")

    def test_a_column_that_is_not_in_the_table(self):
        with self.assertRaises(ValueError):
            MemoryBackend({"jobs": [{"id": "J1", "colour": "blue"}]})


if __name__ == "__main__":
    unittest.main()
