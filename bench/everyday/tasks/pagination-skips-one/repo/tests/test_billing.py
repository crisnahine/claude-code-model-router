import unittest

from slipway import billing, jobs, money
from tests.support import YardCase


class Invoices(YardCase):
    def test_an_invoice(self):
        self.api.post("jobs/15/parts", {"part": 54, "count": 3})
        self.api.post("jobs/15/status", {"status": "done"})
        self.assertEqual(billing.lines(jobs.get(self.db, 15)), [("1.25 h in the shed", 8550), ("3 x hose clamp, 40-60", 630)])
        number = self.api.post("jobs/15/invoice", {})["number"]
        self.assertEqual(self.api.get(f"invoices/{number}"), {
            "number": 32, "job": 15, "issued": "2026-11-13", "total": 11108, "paid": None})
        self.assertRefused(409, "conflict", self.api.post, "jobs/15/invoice", {})

    def test_a_job_that_is_not_ready(self):
        self.assertRefused(409, "conflict", self.api.post, "jobs/14/invoice", {})
        self.db.execute("UPDATE parts SET stock = 1 WHERE number = 53")
        self.api.post("jobs/14/parts", {"part": 53, "count": 1})
        self.api.post("jobs/14/status", {"status": "done"})
        self.assertRefused(409, "conflict", self.api.post, "jobs/14/invoice", {})

    def test_paying(self):
        self.assertEqual(self.api.get("customers/1")["owed"], 22500)
        self.api.post("invoices/31/paid", {"day": "2026-11-02"})
        self.assertEqual((self.api.get("customers/1")["owed"], self.numbers("invoices", open=1)), (0, []))
        self.assertRefused(409, "conflict", self.api.post, "invoices/31/paid", {})

    def test_a_credit_note(self):
        number = self.api.post("invoices/31/credit", {})["number"]
        self.assertEqual((self.api.get(f"invoices/{number}")["total"], self.api.get("customers/1")["owed"]), (-22500, 0))
        self.assertRefused(409, "conflict", self.api.post, "invoices/31/credit", {})
        self.assertRefused(404, "not_found", self.api.post, "invoices/77/credit", {})


class Money(unittest.TestCase):
    def test_parse_and_show(self):
        self.assertEqual([money.parse(text) for text in ("0.05", "12.50", "1200.00")], [5, 1250, 120000])
        self.assertEqual([money.show(cents) for cents in (5, -1250, None)], ["0.05", "-12.50", ""])
        for text in ("12", "12.5", "1,250.00", "-1.00", ""):
            with self.subTest(text), self.assertRaises(ValueError):
                money.parse(text)

    def test_vat(self):
        self.assertEqual([money.with_vat(cents) for cents in (0, 50, 100, 150)], [0, 61, 121, 182])
