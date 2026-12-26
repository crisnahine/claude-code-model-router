import unittest

from tests.helpers import CATALOG, account, entry
from tollbook import invoicing, preview
from tollbook.errors import JournalError

START = entry("2026-04-04T09:12:00Z", "start", plan="starter", seats=1)


class Preview(unittest.TestCase):
    def test_what_a_change_brings(self):
        self.assertEqual(preview.change(account(START), "2026-04-24T14:37:20Z", "team", 2, CATALOG), {
            "from": "2026-04-24", "period_ends": "2026-05-03", "days": 10, "credit": -463, "charge": 2790,
            "before_tax": 2327})

    def test_nothing_to_adjust(self):
        for at, plan, seats in (("2026-05-04T08:00:00Z", "team", 9), ("2026-05-20T08:00:00Z", "starter", 1)):
            found = preview.change(account(START), at, plan, seats, CATALOG)
            self.assertEqual([found[k] for k in ("days", "credit", "charge", "before_tax")], [0, 0, 0, 0])

    def test_same_as_the_invoice(self):
        journal = [START, entry("2026-04-11T08:00:00Z", "change", plan="team", seats=7)]
        found = preview.change(account(*journal), "2026-04-29T08:00:00Z", "business", 7, CATALOG)
        journal.append(entry("2026-04-29T08:00:00Z", "change", plan="business", seats=7))
        lines = invoicing.build(account(*journal), 2, CATALOG)["lines"][2:4]
        self.assertEqual([found["credit"], found["charge"]], [line["amount"] for line in lines])

    def test_refuses(self):
        with self.assertRaises(JournalError):
            preview.change(account(START), "2026-04-01T08:00:00Z", "team", 2, CATALOG)
        with self.assertRaises(JournalError):
            preview.change(account(), "2026-04-01T08:00:00Z", "team", 2, CATALOG)


if __name__ == "__main__":
    unittest.main()
