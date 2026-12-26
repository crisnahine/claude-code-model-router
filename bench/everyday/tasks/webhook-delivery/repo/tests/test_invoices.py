from stallbook import money, pricing
from stallbook.errors import Conflict
from tests.helpers import SATURDAY, AppCase


class InvoiceTest(AppCase):
    def setUp(self):
        super().setUp()
        self.market_id = self.market()
        self.trader_id = self.trader()

    def confirmed(self, pitch="A3", day=SATURDAY):
        booking = self.app.bookings.hold(self.market_id, pitch, day, self.trader_id, "counter", "Clem")
        self.app.bookings.confirm(booking["id"], "Clem")
        return booking["id"], self.app.invoices.of_booking(booking["id"])

    def test_lines_add_up(self):
        _, invoice = self.confirmed()
        self.assertEqual([(line["text"], line["amount"]) for line in invoice["lines"]],
                         [("Pitch A3, 4 m", 2600), ("Weekend market", 520), ("Power supply", 475), ("Food waste", 320)])
        self.assertEqual(invoice["total"], 3915)

    def test_a_long_pitch_is_cheaper(self):
        pitch = {"code": "B1", "metres": 6, "power": 0, "corner": 1}
        self.assertEqual(pricing.total(pricing.lines(pitch, 2, "plants")), 3900 + 585 - 390)

    def test_a_moved_booking_keeps_its_price(self):
        booking = self.app.bookings.hold(self.market_id, "A2", SATURDAY, self.trader_id, "phone", "Clem")
        self.app.bookings.move(booking["id"], "B1", None, "Clem")
        self.app.bookings.confirm(booking["id"], "Clem")
        invoice = self.app.invoices.of_booking(booking["id"])
        self.assertEqual(invoice["total"], booking["price"])
        self.assertEqual(sum(line["amount"] for line in invoice["lines"]), booking["price"])
        self.assertEqual(invoice["lines"][-1]["text"], "Price agreed when booked")

    def test_pay(self):
        _, invoice = self.confirmed()
        self.app.invoices.payment_failed(invoice["id"], "declined", "Card declined", "T4-118", "Clem")
        paid = self.app.invoices.pay(invoice["id"], "T4-119", "Clem")
        self.assertEqual((paid["status"], paid["paid_at"]), ("paid", self.clock.now_text()))
        with self.assertRaises(Conflict):
            self.app.invoices.pay(invoice["id"], "T4-120", "Clem")
        self.assertEqual(self.types()[-2:], ["invoice.payment.failed", "invoice.paid"])

    def test_what_a_cancellation_does(self):
        cases = (("2026-03-14", True, "refunded", "invoice.refunded"), (SATURDAY, True, "kept", "booking.cancelled"),
                 (SATURDAY, False, "written_off", "invoice.written_off"))
        for day, pay, status, last in cases:
            booking_id, invoice = self.confirmed(day=day)
            if pay:
                self.app.invoices.pay(invoice["id"], "T1-7", "Clem")
            self.app.bookings.cancel(booking_id, "ill", "Clem")
            self.assertEqual((self.app.invoices.get(invoice["id"])["status"], self.types()[-1]), (status, last))

    def test_money_as_text(self):
        self.assertEqual([money.text(pence) for pence in (0, 5, 120450, -300)],
                         ["£0.00", "£0.05", "£1,204.50", "-£3.00"])
        self.assertEqual(money.percent(1950, 15), 293)
