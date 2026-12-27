import datetime
import json
import tempfile
import unittest
from pathlib import Path

from pigeonhole.workdays import answer_by, day_zero, holidays, in_time
from tests.helpers import at, case, message

OFF = {datetime.date(2026, 4, 3), datetime.date(2026, 4, 6)}


def day(text):
    return datetime.date.fromisoformat(text)


class AnswerTimes(unittest.TestCase):
    def test_the_two_examples_of_the_page(self):
        self.assertEqual(answer_by(at("2026-03-05", "15:59"), "repairs", OFF), day("2026-03-09"))
        self.assertEqual(answer_by(at("2026-03-05", "16:00"), "repairs", OFF), day("2026-03-10"))

    def test_holidays_and_weekends_are_passed(self):
        self.assertEqual(answer_by(at("2026-04-02"), "repairs", OFF), day("2026-04-08"))

    def test_a_mail_on_a_day_off_counts_from_the_next_working_day(self):
        self.assertEqual(day_zero(at("2026-04-04"), OFF), day("2026-04-07"))

    def test_teams_have_their_own_times(self):
        self.assertEqual(answer_by(at("2026-03-02"), "rents", OFF), day("2026-03-09"))

    def test_urgent_is_the_same_day(self):
        self.assertEqual(answer_by(at("2026-03-02"), "rents", OFF, urgent=True), day("2026-03-02"))

    def test_in_time_until_the_last_evening(self):
        def answered(on, time):
            return case(team="repairs", messages=[message("2026-03-02"), message(on, "reply", time=time)])

        self.assertTrue(in_time(answered("2026-03-04", "23:50"), OFF))
        self.assertFalse(in_time(answered("2026-03-05", "00:10"), OFF))
        self.assertIsNone(in_time(case(), OFF))


class Files(unittest.TestCase):
    def test_all_years_are_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "holidays.json"
            path.write_text(json.dumps({"2026": ["2026-12-25"], "2027": ["2027-01-01"]}))
            self.assertEqual(holidays(path), {day("2026-12-25"), day("2027-01-01")})
