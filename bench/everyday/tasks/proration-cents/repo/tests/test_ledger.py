import unittest

from tests.helpers import ACCOUNTS, CATALOG, account, entry
from tollbook import invoicing, ledger
from tollbook.errors import LedgerError
from tollbook.journal import read

RAW = account(entry("2026-04-04T09:12:00Z", "start", plan="starter", seats=1),
              entry("2026-04-24T14:37:20Z", "change", plan="team", seats=2),
              entry("2026-04-25T14:37:20Z", "addon", addon="handbooks"))


class Postings(unittest.TestCase):
    def test_after_a_change(self):
        found = ledger.postings(invoicing.build(RAW, 2, CATALOG), {"desk": 2, "admin": 1}, CATALOG)
        self.assertEqual(found, [
            ("1200", "", 14596, "invoice total"),
            ("4000", "admin", 154, "Starter"), ("4000", "desk", 309, "Starter"),
            ("4000", "admin", -3720, "Team"), ("4000", "desk", -7440, "Team"),
            ("4200", "admin", -582, "Printed handbooks"), ("4200", "desk", -1163, "Printed handbooks"),
            ("3801", "", -122, "tax reduced"), ("3800", "", -2032, "tax standard")])

    def test_every_account_adds_up(self):
        for path in sorted(ACCOUNTS.glob("*.json")):
            raw = read(path)
            for invoice in invoicing.build_all(raw, 12, CATALOG):
                found = ledger.postings(invoice, raw.get("cost_centres", {}), CATALOG)
                self.assertEqual(sum(cents for _, _, cents, _ in found), 0)

    def test_stops_when_it_does_not_add_up(self):
        broken = {**invoicing.build(RAW, 2, CATALOG), "total": 1}
        with self.assertRaises(LedgerError):
            ledger.postings(broken, {}, CATALOG)

    def test_export(self):
        lines = ledger.export([invoicing.build(RAW, 1, CATALOG)], {}, CATALOG).split("\r\n")
        self.assertEqual(lines, [
            "document;date;account;cost_centre;amount;currency;text",
            "test-account-0001;2026-04-04;1200;;16.54;EUR;invoice total",
            "test-account-0001;2026-04-04;4000;;-13.90;EUR;Starter",
            "test-account-0001;2026-04-04;3800;;-2.64;EUR;tax standard", ""])


if __name__ == "__main__":
    unittest.main()
