import tempfile
import unittest
from pathlib import Path

from bookbridge.books import DeskFile, Locked, RoundsFile, Stale, TokenExpired
from tests.helpers import OAKHAM, SELL, Clock, books


class Books(unittest.TestCase):
    def setUp(self):
        self.desk, self.rounds, self.clock = books()

    def test_changes(self):
        first = self.desk.add(**OAKHAM)
        token = self.desk.changes()["token"]
        self.assertEqual({"entries": [], "deleted": [], "token": token}, self.desk.changes(token))
        second = self.desk.add(**SELL)
        self.desk.remove(first["id"])
        answer = self.desk.changes(token)
        self.assertEqual(([second["id"]], [first["id"]]), ([entry["id"] for entry in answer["entries"]], answer["deleted"]))
        self.assertEqual([], self.desk.changes()["deleted"])

    def test_a_token_is_good_for_a_while(self):
        for book, days in ((self.desk, 91), (self.rounds, 31)):
            entry = book.add(**OAKHAM)
            token = book.changes()["token"]
            book.remove(entry["id"])
            self.clock.on(days=days - 2)
            self.assertEqual([entry["id"]], book.changes(token)["deleted"])
            self.clock.on(days=2)
            with self.assertRaises(TokenExpired):
                book.changes(token)
            self.assertEqual([], book.changes()["entries"])

    def test_times(self):
        self.assertEqual("2026-11-02T08:00:00Z", self.desk.add(**OAKHAM)["changed"]["name"])
        entry = self.rounds.add(**OAKHAM)
        self.assertEqual("2026-11-02T09:00:00+01:00", entry["changed"]["name"])
        self.clock.on()
        entry = self.rounds.edit(entry["id"], town="Cold Barrow")
        self.assertEqual(("2026-11-02T09:00:00+01:00", "2026-11-02T09:01:00+01:00"), (entry["changed"]["name"], entry["changed"]["town"]))

    def test_refusals(self):
        entry = self.desk.add(**OAKHAM)
        self.desk.edit(entry["id"], town="Cold Barrow")
        with self.assertRaises(Stale):
            self.desk.update(entry["id"], entry["rev"], {"town": "Netherwell"})
        with self.assertRaises(Stale):
            self.desk.delete("D99999", 1)
        self.desk.open.add(entry["id"])
        with self.assertRaises(Locked):
            self.desk.delete(entry["id"], self.desk.get(entry["id"])["rev"])
        self.assertEqual("Cold Barrow", self.desk.get(entry["id"])["fields"]["town"])

    def test_a_phone_keeps_less(self):
        numbers = [f"07700 900 {n}" for n in range(100, 105)]
        entry = self.rounds.add(name="Pieter Sell", notes="x" * 200, phones=numbers)
        self.assertEqual((160, 3), (len(entry["fields"]["notes"]), len(entry["fields"]["phones"])))
        self.assertEqual((200, 5), tuple(len(self.desk.add(name="Pieter Sell", notes="x" * 200, phones=numbers)["fields"][field])
                                         for field in ("notes", "phones")))

    def test_answers_are_copies(self):
        entry = self.desk.add(**OAKHAM)
        entry["fields"]["phones"].clear()
        self.assertEqual(2, len(self.desk.get(entry["id"])["fields"]["phones"]))

    def test_on_disk(self):
        for kind in (DeskFile, RoundsFile):
            with self.subTest(kind.__name__), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "book.json"
                book = kind(path, Clock())
                gone, entry = book.add(**SELL), book.add(**OAKHAM)
                token = book.changes()["token"]
                book.remove(gone["id"])
                again = kind(path, Clock())
                self.assertEqual(entry, again.get(entry["id"]))
                self.assertEqual([gone["id"]], again.changes(token)["deleted"])


if __name__ == "__main__":
    unittest.main()
