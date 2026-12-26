import unittest

from tests.helpers import CATALOG, account, entry
from tollbook import invoicing, render

START = entry("2026-04-04T09:12:00Z", "start", plan="starter", seats=1)


class Text(unittest.TestCase):
    def test_after_a_change(self):
        raw = account(START, entry("2026-04-24T14:37:20Z", "change", plan="team", seats=2),
                      entry("2026-04-25T14:37:20Z", "addon", addon="handbooks"))
        lines = render.text(invoicing.build(raw, 2, CATALOG), "Larkmoor Cycles", "eu-central", CATALOG).splitlines()
        self.assertTrue(all(len(line) <= render.WIDTH for line in lines))
        self.assertEqual([" ".join(line.split()) for line in lines], [
            "Invoice test-account-0002 Fennimore Desk Ltd", "Larkmoor Cycles", "Period 2026-05-04 to 2026-06-03",
            "-" * 78, "Credit for Starter, 1 seat -\u20ac4.63", "2026-04-24 to 2026-05-03, 10 days",
            "Charge for Team, 3 seats \u20ac27.90", "2026-04-24 to 2026-05-03, 10 days", "Team, 3 seats \u20ac83.70",
            "Add-on Printed handbooks \u20ac17.45", "-" * 78, "Net \u20ac124.42", "VAT 7 % on \u20ac17.45 \u20ac1.22",
            "VAT 19 % on \u20ac106.97 \u20ac20.32", "To pay \u20ac145.96"])

    def test_in_your_favour(self):
        raw = account(START, entry("2026-04-23T10:00:00Z", "cancel"))
        text = render.text(invoicing.build(raw, 2, CATALOG), "X", "eu-central", CATALOG)
        self.assertIn("In your favour", text)
        self.assertTrue(text.endswith("\u20ac5.51\n"))

    def test_rates(self):
        self.assertEqual([render.rate_text(r) for r in (19000, 8875, 6250, 0)], ["19 %", "8.875 %", "6.25 %", "0 %"])


if __name__ == "__main__":
    unittest.main()
