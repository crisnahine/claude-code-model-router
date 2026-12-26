import unittest

from coldbook.backends import MemoryBackend
from coldbook.reports import dock, invoice, ratecard, stock, temps
from coldbook.store import Store
from tests.helpers import CHAMBERS, store


class Invoice(unittest.TestCase):
    def test_pounds_have_vat(self):
        found = invoice.build(store(), "C001", "2026-11")
        self.assertEqual((3321, 664, 3985), (found["net"], found["vat"], found["gross"]))
        self.assertEqual(("202611-C001", "2026-12-30", "Saltmere"), (found["number"], found["due"], found["town"]))

    def test_euros_have_none(self):
        found = invoice.build(store(), "C002", "2026-11")
        self.assertEqual((5107, 0, 5107), (found["net"], found["vat"], found["gross"]))
        self.assertIn("€51.07", invoice.page(found))

    def test_who_does_not_pay_gets_none(self):
        self.assertIsNone(invoice.build(store(), "C003", "2026-11"))


class Dock(unittest.TestCase):
    def test_sheet(self):
        sheet = dock.build(store(), "HAR", "2026-11-03")
        self.assertEqual(5, sheet["pallets"])
        self.assertEqual([2], [door["door"] for door in sheet["doors"]])
        self.assertEqual(["Aldermoor Fisheries", "Aldermoor Smokehouse"],
                         [move["customer"] for move in sheet["doors"][0]["moves"]])
        self.assertIn("Door 2: 5 pallets", dock.page(sheet))


class Stock(unittest.TestCase):
    def test_evening(self):
        rows = {(row["site"], row["class"]): row for row in stock.build(store(), "2026-11-03")["rows"]}
        self.assertEqual((1, 1, 40), tuple(rows["HAR", "chill"][key] for key in ("lots", "taken", "places")))
        self.assertEqual((1, 2, 80), tuple(rows["SAL", "frozen"][key] for key in ("lots", "taken", "places")))
        self.assertEqual(0, rows["HAR", "frozen"]["lots"])

    def test_gone_on_the_day_it_left(self):
        rows = {(row["site"], row["class"]): row for row in stock.build(store(), "2026-11-05")["rows"]}
        self.assertEqual(0, rows["HAR", "chill"]["lots"])


class RateCard(unittest.TestCase):
    def pence(self, day, customer=None):
        return {(row["kind"], row["code"]): row["pence"] for row in ratecard.build(store(), day, customer)["rows"]}

    def test_an_agreed_rate(self):
        self.assertEqual(50, self.pence("2026-11-03", "C002")["storage", "frozen"])
        self.assertEqual(55, self.pence("2026-01-31", "C002")["storage", "frozen"])

    def test_an_agreement_that_ended(self):
        self.assertEqual(44, self.pence("2026-05-31", "C001")["storage", "chill"])
        self.assertEqual(48, self.pence("2026-06-01", "C001")["storage", "chill"])


class Temperatures(unittest.TestCase):
    def build(self, tenths):
        rows = [{"id": f"T{n}", "at": f"2026-11-03T{n // 2:02}:{n % 2 * 30:02}", "site": "HAR", "chamber": "HAR-2",
                 "tenths": value} for n, value in enumerate(tenths)]
        return temps.build(Store(MemoryBackend({"chambers": CHAMBERS, "readings": rows})), "2026-11-03")["breaches"]

    def test_three_in_a_row(self):
        self.assertEqual([{"chamber": "HAR-2", "from": "2026-11-03T00:30", "to": "2026-11-03T01:30", "worst": -120}],
                         self.build([-200, -170, -120, -160, -200, -170, -170]))

    def test_until_the_last_reading(self):
        self.assertEqual(1, len(self.build([-200, -170, -120, -160])))

    def test_the_ends_of_the_range_are_fine(self):
        self.assertEqual([], self.build([-180, -240, -180, -240]))


if __name__ == "__main__":
    unittest.main()
