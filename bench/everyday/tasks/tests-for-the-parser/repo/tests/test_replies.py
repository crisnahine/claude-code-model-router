import datetime
import unittest
from pathlib import Path

from pigeonhole import replies
from tests.helpers import case

TEMPLATES = Path(__file__).resolve().parent.parent / "data" / "templates"
DUE = datetime.date(2026, 11, 9)


class Fill(unittest.TestCase):
    def test_every_name_is_filled_in(self):
        text = "{{first_name}}, {{number}}: {{ subject }} by {{answer_by}} from {{team}}"
        self.assertEqual(replies.fill(text, case(team="rents"), DUE),
                         "Ada, WH-1001: A question by Monday 9 November from the rents team")

    def test_nobody_has_no_name(self):
        self.assertEqual(replies.fill("Dear {{first_name}}", case(sender=""), DUE), "Dear neighbour")

    def test_an_unknown_name_is_an_error(self):
        with self.assertRaises(ValueError):
            replies.fill("Dear {{firstname}}", case(), DUE)

    def test_all_our_replies_can_be_filled_in(self):
        for name in replies.names(TEMPLATES):
            with self.subTest(name):
                self.assertNotIn("{{", replies.draft(TEMPLATES, name, case(), DUE))

    def test_a_reply_that_isnt_there(self):
        with self.assertRaises(ValueError):
            replies.draft(TEMPLATES, "goodbye", case(), DUE)
