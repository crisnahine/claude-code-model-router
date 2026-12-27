import unittest
from datetime import date, timedelta

from jobs import payouts
from regdesk import office, payments, refunds, results, sessions, settings, statuses, web
from regdesk.store import Store, WrongStatus

DAY = date(2027, 1, 11)


class Registrations(unittest.TestCase):
    def setUp(self):
        self.store, self.settings = Store(":memory:", DAY), settings.load("production")
        self.store.add_session("B2-2027-03", DAY + timedelta(days=60), 1)
        self.first = web.begin(self.store, "Odile Farrant", "B2-2027-03")

    def accepted(self):
        web.submit(self.store, self.first)
        office.accept(self.store, self.settings, self.first)

    def test_from_the_form_to_the_place(self):
        self.accepted()
        self.assertEqual(("payment_due", "2027-01-21"), (self.first.status, self.first.due_on))
        payments.received(self.store, "VLC-000001", 18500)
        self.assertEqual(("confirmed", 18500), (self.store.get(1).status, self.store.get(1).paid_cents))
        self.assertIsNone(payments.received(self.store, "VLC-000009", 18500))

    def test_the_waiting_list(self):
        self.accepted()
        second = web.begin(self.store, "Imre Solvang", "B2-2027-03")
        web.submit(self.store, second)
        office.accept(self.store, self.settings, second)
        self.assertEqual("waitlisted", second.status)
        web.withdraw(self.store, self.settings, self.first)
        sessions.offer_places(self.store, self.settings, "B2-2027-03")
        self.assertEqual("offered", self.store.get(2).status)

    def test_withdrawing_in_time_and_too_late(self):
        self.accepted()
        registration = payments.received(self.store, "VLC-000001", 18500)
        self.store.today = DAY + timedelta(days=50)
        web.withdraw(self.store, self.settings, registration)
        self.assertEqual("withdrawn", registration.status)
        self.store.move(registration, statuses.CONFIRMED, "for this test")
        self.store.today = DAY
        web.withdraw(self.store, self.settings, registration)
        payouts.book(self.store, ["1 OK"])
        self.assertEqual("refunded", self.store.get(1).status)

    def test_companies_get_no_refund(self):
        one = office.register_for_company(self.store, "Halloway Freight", "B2-2027-03", ["Bo Lindqvast"])[0]
        self.assertFalse(refunds.start(self.store, one, "test"))
        self.assertEqual("invoiced", one.status)

    def test_results(self):
        self.store.move(self.first, statuses.SAT, "for this test")
        results.enter(self.store, self.first, 58)
        results.publish(self.store, self.first, 58)
        web.appeal(self.store, self.settings, self.first)
        results.enter(self.store, self.first, 61)
        results.publish(self.store, self.first, 61)
        results.print_certificate(self.store, self.first)
        with self.assertRaises(WrongStatus):
            web.appeal(self.store, self.settings, self.first)

    def test_every_status_has_a_label(self):
        names = {value for name, value in vars(statuses).items() if name.isupper() and isinstance(value, str)}
        self.assertEqual(names, set(statuses.LABELS))
