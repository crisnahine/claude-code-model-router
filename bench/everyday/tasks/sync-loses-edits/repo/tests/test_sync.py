import json
import unittest

from bookbridge.sync import sync
from tests.helpers import OAKHAM, SELL, books, by_name


class Sync(unittest.TestCase):
    def setUp(self):
        self.desk, self.rounds, self.clock = books()
        self.state = None

    def sync(self):
        state, report = sync(self.desk, self.rounds, self.state)
        self.state = json.loads(json.dumps(state))
        self.clock.on()
        return report

    def test_new_entries_go_both_ways(self):
        self.desk.add(**OAKHAM)
        self.rounds.add(**SELL)
        self.sync()
        self.assertEqual({"Marit Oakham", "Pieter Sell"}, set(by_name(self.desk)))
        self.assertEqual({"Marit Oakham", "Pieter Sell"}, set(by_name(self.rounds)))
        self.assertEqual(by_name(self.desk)["Marit Oakham"]["fields"], by_name(self.rounds)["Marit Oakham"]["fields"])

    def test_the_same_person_in_both_is_one(self):
        self.desk.add(**OAKHAM)
        self.rounds.add(name="Marit Oakham", phones=["07700 900 777"], emails=["marit@oakhamdairy.example"])
        self.sync()
        self.assertEqual((1, 1), (len(self.desk.entries), len(self.rounds.entries)))
        self.assertEqual(["+447700900118", "+441632960233", "+447700900777"], by_name(self.rounds)["Marit Oakham"]["fields"]["phones"])

    def test_an_edit_goes_over(self):
        entry = self.desk.add(**OAKHAM)
        self.sync()
        self.desk.edit(entry["id"], town="Upper Netherwell")
        self.sync()
        self.assertEqual("Upper Netherwell", by_name(self.rounds)["Marit Oakham"]["fields"]["town"])
        self.rounds.edit(by_name(self.rounds)["Marit Oakham"]["id"], tags=["dairy", "sheep"])
        self.sync()
        self.assertEqual(["dairy", "sheep"], self.desk.get(entry["id"])["fields"]["tags"])

    def test_edits_of_two_fields_meet(self):
        entry = self.desk.add(**OAKHAM)
        self.sync()
        self.desk.edit(entry["id"], notes="Gate code 9021.")
        self.rounds.edit(by_name(self.rounds)["Marit Oakham"]["id"], town="Netherwell Moor")
        self.sync()
        for book in (self.desk, self.rounds):
            held = by_name(book)["Marit Oakham"]["fields"]
            self.assertEqual(("Gate code 9021.", "Netherwell Moor"), (held["notes"], held["town"]))

    def test_a_deletion_goes_over(self):
        entry = self.desk.add(**OAKHAM)
        self.sync()
        self.desk.remove(entry["id"])
        self.sync()
        self.assertEqual({}, self.rounds.entries)

    def test_an_edit_is_worth_more_than_a_deletion(self):
        entry = self.desk.add(**OAKHAM)
        self.sync()
        self.desk.remove(entry["id"])
        self.rounds.edit(by_name(self.rounds)["Marit Oakham"]["id"], town="Netherwell Moor")
        self.sync()
        self.assertEqual("Netherwell Moor", by_name(self.desk)["Marit Oakham"]["fields"]["town"])
        self.assertEqual(1, len(self.rounds.entries))

    def test_an_open_entry_does_not_stop_the_others(self):
        first, second = self.desk.add(**OAKHAM), self.desk.add(**SELL)
        self.sync()
        self.rounds.open.add(by_name(self.rounds)["Marit Oakham"]["id"])
        self.desk.edit(first["id"], town="Upper Netherwell")
        self.desk.edit(second["id"], town="Cold Barrow Hill")
        report = self.sync()
        self.assertEqual("Cold Barrow Hill", by_name(self.rounds)["Pieter Sell"]["fields"]["town"])
        self.assertEqual(1, report.counts["left"])

    def test_the_old_state_is_left_alone(self):
        self.desk.add(**OAKHAM)
        self.sync()
        before = json.dumps(self.state)
        self.desk.add(**SELL)
        sync(self.desk, self.rounds, self.state)
        self.assertEqual(before, json.dumps(self.state))

    def test_a_state_of_another_version(self):
        with self.assertRaises(ValueError):
            sync(self.desk, self.rounds, {"version": 7})


if __name__ == "__main__":
    unittest.main()
