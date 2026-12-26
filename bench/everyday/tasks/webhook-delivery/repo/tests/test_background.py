import json

from stallbook import maintenance, reports
from tests.helpers import SATURDAY, AppCase, FakeTransport


class AuditTest(AppCase):
    def test_the_chain(self):
        self.trader()
        self.market()
        self.trader("Ada Quill", "crafts", "ada@quill.example")
        self.app.tick()
        self.assertIsNone(self.app.audit.verify())
        rows = self.app.db.all("SELECT event FROM audit_log ORDER BY seq")
        self.assertEqual([json.loads(row["event"])["data"]["trader"]["name"] for row in rows],
                         ["Zoë Brannigan", "Ada Quill"])
        self.app.db.execute("UPDATE audit_log SET event = replace(event, 'Quill', 'Quell') WHERE seq = 2")
        self.assertEqual(self.app.audit.verify(), 2)


class NoticeTest(AppCase):
    settings = {"mail_url": "https://relay.example/send"}

    def setUp(self):
        super().setUp()
        booking = self.app.bookings.hold(self.market(), "A2", SATURDAY, self.trader(), "web", "Clem")
        self.app.bookings.confirm(booking["id"], "Clem")

    def test_a_confirmation_is_mailed(self):
        self.app.tick()
        ((url, _, body, timeout),) = self.transport.sent
        message = json.loads(body)
        self.assertEqual((url, timeout, message["to"]), ("https://relay.example/send", 20, "zoe@brannigan.example"))
        self.assertIn("Hello Zoë Brannigan,", message["text"])
        self.assertIn("£26.60", message["text"])
        self.app.tick()
        self.assertEqual(len(self.transport.sent), 1)

    def test_the_relay_is_down(self):
        self.app.notices.transport = down = FakeTransport(None, 503)
        for _ in range(3):
            self.app.tick()
        self.assertEqual(len(down.sent), 3)
        self.assertEqual(self.app.notices.waiting(), [])


class MaintenanceTest(AppCase):
    def test_old_events_go_when_all_have_read_them(self):
        self.trader()
        self.clock.advance(days=15)
        self.assertEqual(maintenance.run(self.app)["events"], 0)
        self.app.tick()
        self.trader("Ada Quill", "crafts", "ada@quill.example")
        self.app.tick()
        self.assertEqual(self.app.nightly()["events"], 1)
        self.assertEqual([event.data["trader"]["name"] for event in self.app.events.after(0)], ["Ada Quill"])

    def test_old_bookings(self):
        booking = self.app.bookings.hold(self.market(), "A2", SATURDAY, self.trader(), "web", "Clem")
        self.clock.advance(hours=1)
        self.app.tick()
        self.clock.advance(days=401)
        self.assertEqual(self.app.nightly()["bookings"], 1)
        self.assertEqual(self.app.bookings.find(), [])
        self.assertTrue(booking)


class ReportTest(AppCase):
    def setUp(self):
        super().setUp()
        market_id, trader_id = self.market(), self.trader("Ada Quill", "crafts", "ada@quill.example")
        self.market("Tanner's Row", 3)
        bookings = [self.app.bookings.hold(market_id, pitch, SATURDAY, trader_id, "web", "Clem")["id"]
                    for pitch in ("A1", "A2", "A3")]
        for booking_id in bookings[:2]:
            self.app.bookings.confirm(booking_id, "Clem")
        self.app.invoices.pay(self.app.invoices.of_booking(bookings[0])["id"], "T1-1", "Clem")

    def test_occupancy(self):
        self.assertEqual(reports.occupancy(self.app, SATURDAY),
                         "market,name,pitches,held,confirmed,taken\nMK-000001,Vättern Square,4,1,2,75%\n")

    def test_takings(self):
        self.assertEqual(reports.takings(self.app, "2026-03-01", "2026-03-31").splitlines()[1:], [
            "MK-000001,Vättern Square,4000,£19.50", "MK-000001,Vättern Square,4010,£2.93",
            "MK-000001,Vättern Square,4020,£3.90"])

    def test_unpaid(self):
        self.assertEqual(reports.unpaid(self.app).splitlines()[1:],
                         ["IN-000002,2026-03-07,A2,Ada Quill,ada@quill.example,£23.40"])
