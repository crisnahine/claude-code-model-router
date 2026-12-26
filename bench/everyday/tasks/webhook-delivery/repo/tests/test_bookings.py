from stallbook.errors import BadRequest, Conflict, NotFound
from tests.helpers import SATURDAY, AppCase


class BookingTest(AppCase):
    def setUp(self):
        super().setUp()
        self.market_id = self.market()
        self.trader_id = self.trader()

    def hold(self, pitch="A2", day=SATURDAY, trader_id=None):
        return self.app.bookings.hold(self.market_id, pitch, day, trader_id or self.trader_id, "web", "Clem")

    def test_hold_and_confirm(self):
        booking = self.hold()
        self.assertEqual((booking["status"], booking["held_until"]), ("held", "2026-03-02T08:30:00.000Z"))
        booking = self.app.bookings.confirm(booking["id"], "Clem")
        self.assertEqual((booking["status"], booking["held_until"]), ("confirmed", None))
        self.assertEqual(self.types(), ["trader.registered", "booking.held", "booking.confirmed", "invoice.issued"])

    def test_a_pitch_is_taken_once(self):
        self.hold()
        with self.assertRaises(Conflict) as caught:
            self.hold()
        self.assertEqual(caught.exception.code, "pitch_taken")
        self.hold(day="2026-03-14")

    def test_a_hold_runs_out(self):
        booking = self.hold()
        self.clock.advance(minutes=29, seconds=59)
        self.app.tick()
        self.assertEqual(self.app.bookings.get(booking["id"])["status"], "held")
        self.clock.advance(seconds=1)
        self.app.tick()
        self.assertEqual(self.app.bookings.get(booking["id"])["status"], "expired")
        self.assertEqual(self.types()[-1], "booking.expired")
        with self.assertRaises(Conflict):
            self.app.bookings.confirm(booking["id"], "Clem")
        self.hold()

    def test_move(self):
        booking = self.hold()
        moved = self.app.bookings.move(booking["id"], "B1", None, "Clem")
        self.assertEqual((moved["pitch"], moved["day"], moved["price"]), ("B1", SATURDAY, booking["price"]))
        event = self.app.events.after(0)[-1]
        self.assertEqual((event.type, event.data["from"]), ("booking.moved", {"pitch": "A2", "day": SATURDAY}))
        with self.assertRaises(BadRequest):
            self.app.bookings.move(booking["id"], "B1", SATURDAY, "Clem")

    def test_the_market_must_trade(self):
        for day in ("2026-03-08", "2026-02-28"):
            with self.assertRaises((Conflict, BadRequest)):
                self.hold(day=day)
        self.app.markets.close_day(self.market_id, SATURDAY, "Road works", "Mina")
        with self.assertRaises(Conflict) as caught:
            self.hold()
        self.assertEqual(caught.exception.code, "market_closed")
        with self.assertRaises(NotFound):
            self.hold(pitch="Z9", day="2026-03-14")

    def test_a_flagged_trader_cant_book(self):
        self.app.traders.set_risk(self.trader_id, 60, "Mina")
        with self.assertRaises(Conflict) as caught:
            self.hold()
        self.assertEqual(caught.exception.code, "trader_flagged")
        self.app.traders.set_risk(self.trader_id, 59, "Mina")
        self.hold()

    def test_events_name_the_actor(self):
        booking = self.hold()
        self.app.bookings.cancel(booking["id"], "changed plans", "Clem", "third time this month")
        data = self.app.events.after(0)[-1].data
        self.assertEqual((data["reason"], data["_staff_note"], data["_actor"]),
                         ("changed plans", "third time this month", "Clem"))
        self.assertEqual(data["trader"], {"id": self.trader_id, "name": "Zoë Brannigan", "trade": "food",
                                          "_risk_score": 0})
