import datetime
import unittest

from counter.statements import next_run, on_stop, statement

TODAY = datetime.date(2026, 12, 1)


def invoice(days_late, total, paid=0):
    return {"due": TODAY - datetime.timedelta(days=days_late), "total": total, "paid": paid}


class Statements(unittest.TestCase):
    def test_columns(self):
        found = statement([invoice(0, 100), invoice(1, 200), invoice(30, 10), invoice(31, 400), invoice(61, 800, 300)], TODAY)
        self.assertEqual(found, {"not due": 100, "to 30 days": 210, "to 60 days": 400, "older": 500})

    def test_an_account_on_stop(self):
        self.assertFalse(on_stop([invoice(60, 100), invoice(90, 50, 50)], TODAY))
        self.assertTrue(on_stop([invoice(61, 1)], TODAY))

    def test_the_next_run(self):
        self.assertEqual(next_run(datetime.date(2026, 12, 31)), datetime.date(2027, 1, 1))


if __name__ == "__main__":
    unittest.main()
