import unittest

from pigeonhole.case import bare_subject, from_dict, problems, to_dict
from tests.helpers import at, case, message


class Subjects(unittest.TestCase):
    def test_prefixes_go_however_many_there_are(self):
        self.assertEqual(bare_subject("Re: AW: Fwd: Broken window"), "Broken window")

    def test_a_case_number_goes(self):
        self.assertEqual(bare_subject("Re: [WH-1042] Hot water"), "Hot water")

    def test_a_word_that_begins_like_a_prefix_stays(self):
        self.assertEqual(bare_subject("Rent: a question"), "Rent: a question")

    def test_no_subject(self):
        self.assertEqual(bare_subject(" Re: "), "(no subject)")


class Turns(unittest.TestCase):
    def test_a_new_case_waits_for_us_from_its_first_mail(self):
        self.assertEqual(case().waiting_since(), at("2026-03-02"))

    def test_a_reply_ends_our_turn_and_the_next_mail_begins_it(self):
        talk = [message("2026-03-02"), message("2026-03-03", "reply"), message("2026-03-05"), message("2026-03-06")]
        self.assertIsNone(case(messages=talk[:2]).waiting_since())
        self.assertEqual(case(messages=talk).waiting_since(), at("2026-03-05"))

    def test_a_note_is_no_answer(self):
        self.assertIsNone(case(messages=[message("2026-03-02"), message("2026-03-03", "note")]).first_answer())

    def test_a_closed_case_waits_for_nobody(self):
        closed = case(status="closed")
        self.assertIsNone(closed.waiting_since())
        self.assertEqual(closed.closed_on(), at("2026-03-02"))


class Records(unittest.TestCase):
    def test_there_and_back(self):
        one = case(tags=["water"], messages=[message("2026-03-02"), message("2026-03-04", "reply", by="Ines")])
        self.assertEqual(from_dict(to_dict(one)), one)

    def test_a_sound_case_has_no_problems(self):
        self.assertEqual(problems(case()), [])

    def test_problems_are_all_named(self):
        broken = case(number="1001", status="done", tags=["Two words"], messages=[message("2026-03-04"), message("2026-03-02")])
        self.assertEqual(len(problems(broken)), 4)
