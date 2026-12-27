import io
import unittest
from datetime import date

from lanebook import cli, probes, settings, timetable
from lanebook.store import Store
from tests.helpers import Clock

WELL = {"http://10.4.0.20/state": {"gates": {"harbour": "ready", "mill": "ready"}},
        "https://terminals.corvale-pay.example/v2/merchants/merrowdale/ping": {"merchant": "active"},
        "https://relay.fennick.example/status": {"queue": 12}, "http://10.4.0.31/state": {}}


class Probes(unittest.TestCase):
    def build(self, days=30, **answers):
        store = Store()
        store.create()
        timetable.fill(store, date(2026, 12, 7), days)
        self.answers = {**WELL, **answers}
        return probes.build(settings.load(), store, Clock(), self.answers.__getitem__)

    def test_all_is_well(self):
        self.assertEqual([probe() for probe in self.build().values()], [None] * 5)

    def test_the_timetable_ends(self):
        self.assertEqual(self.build(days=5)["database"](), "timetable ends on 2026-12-11")
        with self.assertRaises(LookupError):
            self.build(days=0)["database"]()

    def test_what_needs_a_look(self):
        made = self.build(**{"http://10.4.0.20/state": {"gates": {"harbour": "open", "mill": "ready"}},
                             "https://relay.fennick.example/status": {"queue": 501}})
        self.assertEqual(made["turnstiles"](), "gates not ready: harbour")
        self.assertEqual(made["mail"](), "501 mails wait at the relay")

    def test_a_merchant_who_may_not_sell(self):
        made = self.build(**{"https://terminals.corvale-pay.example/v2/merchants/merrowdale/ping": {"merchant": "blocked"}})
        with self.assertRaises(PermissionError):
            made["payments"]()


class Doctor(unittest.TestCase):
    def test_what_it_prints(self):
        def broken():
            raise ConnectionRefusedError("nobody listens")

        made = dict.fromkeys(("database", "turnstiles", "payments", "lockers"), lambda: None)
        out = io.StringIO()
        code = cli.doctor(None, settings.load(), out, {**made, "mail": broken})
        self.assertEqual(code, 1)
        self.assertIn("mail        ConnectionRefusedError: nobody listens\n", out.getvalue())
        self.assertIn("lockers     not in use\n", out.getvalue())


if __name__ == "__main__":
    unittest.main()
