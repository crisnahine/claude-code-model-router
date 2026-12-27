import datetime as dt

from alderwick import bookings, clock, invoices, members, reports
from alderwick.errors import BadRequest, Conflict, Forbidden
from alderwick.jobs import reminders
from alderwick.mail import outbox
from tests.support import HouseCase


def at(day, hour, minute=0):
    return dt.datetime(2026, 11, day, hour, minute, tzinfo=dt.timezone.utc)


class Booking(HouseCase):
    def test_one_may_follow_another(self):
        bookings.book(self.conn, self.sunna, self.board, at(4, 9), at(4, 10))
        bookings.book(self.conn, self.odd, self.board, at(4, 10), at(4, 11))
        with self.assertRaises(Conflict):
            bookings.book(self.conn, self.odd, self.board, at(4, 9, 45), at(4, 10, 15))

    def test_times_that_are_no_good(self):
        for start, end in (
            (at(4, 9, 5), at(4, 10)),  # not on a quarter
            (at(4, 9), at(4, 9)),
            (at(4, 7), at(4, 15, 15)),  # over 8 hours
            (at(3, 10), at(3, 11)),  # over
            (at(8, 10), at(8, 11)),  # a Sunday
            (at(7, 16), at(7, 18)),  # a Saturday evening
        ):
            with self.assertRaises(BadRequest, msg=f"{start} to {end}"):
                bookings.book(self.conn, self.sunna, self.booth, start, end)

    def test_five_to_come(self):
        for hour in range(9, 14):
            bookings.book(self.conn, self.sunna, self.booth, at(4, hour), at(4, hour + 1))
        with self.assertRaises(Conflict):
            bookings.book(self.conn, self.sunna, self.booth, at(4, 15), at(4, 16))


class Cancelling(HouseCase):
    def test_free_until_two_hours_before(self):
        first = bookings.book(self.conn, self.sunna, self.booth, at(3, 12, 15), at(3, 13))
        second = bookings.book(self.conn, self.sunna, self.booth, at(3, 12), at(3, 12, 15))
        self.assertEqual(bookings.cancel(self.conn, self.sunna, first.id).cancelled, "free")
        self.assertEqual(bookings.cancel(self.conn, self.sunna, second.id).cancelled, "late")

    def test_whose_it_is(self):
        own = bookings.book(self.conn, self.odd, self.booth, at(4, 12), at(4, 13))
        with self.assertRaises(Forbidden):
            bookings.cancel(self.conn, self.sunna, own.id)

    def test_somebody_who_leaves(self):
        booking = bookings.book(self.conn, self.sunna, self.booth, at(4, 12), at(4, 13))
        members.deactivate(self.conn, self.sunna.id)
        self.assertEqual(bookings.load(self.conn, booking.id).cancelled, "free")


class Invoicing(HouseCase):
    def test_what_goes_beyond_the_plan(self):
        bookings.book(self.conn, self.sunna, self.board, at(4, 9), at(4, 10, 15))  # 3.75 credits
        late = bookings.book(self.conn, self.sunna, self.booth, at(3, 11), at(3, 12, 15))  # 0.625, late
        bookings.cancel(self.conn, self.sunna, late.id)
        clock.stop_at(dt.datetime(2026, 12, 1, 3, 20, tzinfo=dt.timezone.utc))
        self.assertEqual(invoices.write_month(self.conn, 2026, 11), 2)
        self.assertEqual(invoices.write_month(self.conn, 2026, 11), 0)
        self.assertEqual(
            invoices.of_member(self.conn, self.sunna.id), [{"month": "2026-11", "plan_price": 32000, "amount": 32900}]
        )


class Mornings(HouseCase):
    def setUp(self):
        super().setUp()
        bookings.book(self.conn, self.sunna, self.board, at(4, 14), at(4, 15, 30))
        bookings.book(self.conn, self.sunna, self.booth, at(4, 9), at(4, 9, 15))
        clock.stop_at(at(4, 3, 20))

    def test_reminders(self):
        self.assertEqual(reminders.run(self.conn), 1)
        (_, text), = outbox(self.conn, self.sunna.email)
        self.assertIn("  09:00  Phone booth, Harbour\n  14:00  Board room, Harbour\n", text)

    def test_front_desk(self):
        self.assertEqual(
            reports.front_desk(self.conn, "Harbour"),
            "Harbour, 2026-11-04\n09:00-09:15  Phone booth     Sunna Reyk\n14:00-15:30  Board room      Sunna Reyk\n",
        )

    def test_usage(self):
        text = reports.usage(self.conn, 2026, 11)
        self.assertIn("open for 326 hours", text)
        self.assertIn("Harbour     Board room         1.50 h   0.5 %", text)
