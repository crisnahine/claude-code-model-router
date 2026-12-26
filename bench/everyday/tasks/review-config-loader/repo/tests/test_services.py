import datetime
import unittest
from decimal import Decimal
from pathlib import Path

from moorings.services import billing, booking, fares, gangway, harbour, notices, reports, tides
from moorings.services.runtime import REQUIRED, configure

ROOT = Path(__file__).resolve().parent.parent / "config"
NOON = datetime.datetime(2026, 6, 8, 12, 0, tzinfo=datetime.timezone.utc)


def config_of(service, **overrides):
    return configure(service, "staging", {name.replace("__", "."): text for name, text in overrides.items()}, environ={}, root=ROOT)


class ShippedFilesTest(unittest.TestCase):
    def test_every_service_starts_in_every_environment_but_production(self):
        for environment in ("staging", "development"):
            for service in REQUIRED:
                config = configure(service, environment, environ={}, root=ROOT)
                self.assertEqual(config.get("environment.name"), environment)

    def test_harbour(self):
        config = config_of("booking")
        self.assertEqual(list(harbour.berths(config)), [1, 2, 3, 4, 5, 6])
        self.assertEqual(harbour.next_free({1, 2, 4}, config), 3)
        self.assertEqual(harbour.channels(config), (12, 72))
        self.assertEqual(len(harbour.routes(config)), 9)
        with self.assertRaises(ValueError):
            harbour.channels(config_of("booking", harbour__vhf_channel="16"))


class BookingTest(unittest.TestCase):
    def setUp(self):
        self.now = NOON
        self.book = booking.HoldBook(config_of("booking"), lambda: self.now)
        self.sailing = booking.Sailing("WT-1500", NOON + datetime.timedelta(hours=3), seats=12, lane_metres=20.0)

    def test_a_hold_runs_out(self):
        first = self.book.hold(self.sailing, booking.Party(8, 4.5))
        with self.assertRaises(booking.Full):
            self.book.hold(self.sailing, booking.Party(5))
        self.now += datetime.timedelta(minutes=15)
        self.assertIsNone(self.book.pay(first.number))
        self.assertEqual(self.book.free(self.sailing), (12, 20.0))

    def test_a_paid_hold_stays(self):
        hold = self.book.hold(self.sailing, booking.Party(2))
        self.book.pay(hold.number)
        self.now += datetime.timedelta(hours=1)
        self.assertEqual(self.book.free(self.sailing), (10, 20.0))

    def test_closes_before_departure(self):
        self.now = self.sailing.departs - datetime.timedelta(minutes=10)
        with self.assertRaises(booking.Closed):
            self.book.hold(self.sailing, booking.Party(1))


class FaresTest(unittest.TestCase):
    def test_total(self):
        trip = fares.Trip(Decimal("7.5"), adults=2, children=1, vehicle_metres=Decimal("4.5"), is_return=True)
        self.assertEqual(fares.total(trip, config_of("booking")), Decimal("1192"))

    def test_too_long(self):
        with self.assertRaises(ValueError):
            fares.total(fares.Trip(Decimal(3), vehicle_metres=Decimal(20)), config_of("booking"))


class GangwayTest(unittest.TestCase):
    def test_gates(self):
        opens, closes = gangway.gates(NOON, config_of("gangway"))
        self.assertEqual((opens.hour, opens.minute, closes.minute), (11, 20, 57))

    def test_plan(self):
        config = config_of("gangway", gangway__deck__lanes="3", gangway__deck__lane_length="20", gangway__deck__tall_lanes="3")
        plan = gangway.plan([gangway.Vehicle("T1", "trucks", 16.0, True), gangway.Vehicle("C1", "cars", 4.5),
                             gangway.Vehicle("T2", "trucks", 12.0, True), gangway.Vehicle("B1", "coaches", 14.0)], config)
        self.assertEqual([[vehicle.plate for vehicle in lane.vehicles] for lane in plan.lanes], [["B1", "C1"], [], ["T1"]])
        self.assertIn("No room: T2", plan.as_text())

    def test_late_list(self):
        config = config_of("gangway", gangway__paper_width="20")
        self.assertEqual(gangway.late_list({"1": "Aas", "2": "Berge", "3": "Dahlen", "4": "Eide"}, {"2"}, config),
                         ["Aas, Dahlen, Eide"])


class TidesTest(unittest.TestCase):
    def test_windows(self):
        config = config_of("tides")
        self.assertAlmostEqual(tides.needed("tern", "tarn", config), -0.45)
        found = tides.windows("tern", "tarn", NOON, NOON + datetime.timedelta(days=1), config)
        self.assertTrue(1 <= len(found) <= 3)
        self.assertTrue(all(tides.height(window.start) >= -0.45 for window in found))

    def test_forecast(self):
        config = config_of("tides")
        self.assertFalse(tides.forecast_is_old(NOON, NOON + datetime.timedelta(hours=6), config))
        self.assertTrue(tides.forecast_is_old(NOON, NOON + datetime.timedelta(hours=7), config))


class BillingTest(unittest.TestCase):
    customer = billing.Customer(4711, "Tarn Fish", "freight")

    def test_invoice(self):
        config = config_of("billing")
        found = billing.invoice(self.customer, 12, [Decimal("1000"), Decimal("250.50")], Decimal(0), NOON.date(), config)
        self.assertEqual((found.number, found.vat, found.due.isoformat()), ("WFL-2026-00012", Decimal("150.06"), "2026-06-22"))
        self.assertEqual(found.reference, "0047110000012" + billing.check_digit("0047110000012"))
        self.assertEqual(billing.check_digit("7992739871"), "3")
        self.assertEqual(billing.bank_request(found, config)[1], {"Authorization": "Bearer staging"})
        self.assertEqual(billing.reminders(found, datetime.date(2026, 7, 8), config), ((1, Decimal(0)), (2, Decimal("70.00"))))

    def test_limit(self):
        with self.assertRaises(billing.LimitReached):
            billing.invoice(billing.Customer(1, "New"), 1, [Decimal(40000)], Decimal(9000), NOON.date(), config_of("billing"))


class NoticesTest(unittest.TestCase):
    def test_messages(self):
        config = config_of("notices", notices__sms__enabled="yes", notices__sms_length="60")
        passenger = notices.Passenger("K7", "k@example.org", "+4790000000", "en")
        found = notices.messages("cancelled", passenger, {"route": "Tarn", "time": "14:10"}, NOON, config)
        self.assertEqual([way for way, *_ in found][:2], ["mail", "sms"])
        self.assertIn("https://staging.wexholm.example/departures", found[0][2])
        self.assertTrue(all(len(text) <= 60 for way, _, text, _ in found if way == "sms"))

    def test_quiet_hours(self):
        config = config_of("notices")
        night = NOON.replace(hour=23)
        self.assertEqual(notices.send_at("cancelled", night, config), night)
        self.assertEqual(notices.send_at("paid", night, config), datetime.datetime(2026, 6, 9, 6, tzinfo=datetime.timezone.utc))


class ReportsTest(unittest.TestCase):
    def test_report(self):
        sailed = [reports.Sailed("wexholm-tarn", 0, 8, 200, count) for count in (190, 196, 188)]
        sailed += [reports.Sailed("wexholm-tarn", 0, 21, 200, count) for count in (30, 22, 41)]
        sailed += [reports.Sailed("wexholm-tarn", 5, 8, 200, 10)]
        config = config_of("reports")
        found = reports.rows(sailed, config)
        self.assertEqual([(row.hour, row.remark) for row in found], [(8, "add one?"), (21, "take it out?")])
        self.assertTrue(reports.as_text(found, config).startswith("Occupancy, Wexholm Ferry Lines\n"))


if __name__ == "__main__":
    unittest.main()
