import unittest

from pigeonhole.routing import has_word, route, urgent
from tests.helpers import RULES, case, message


class Words(unittest.TestCase):
    def test_whole_words_alone(self):
        self.assertTrue(has_word("The LIFT is stuck.", ["lift"]))
        self.assertFalse(has_word("shoplifting", ["lift"]))

    def test_a_star_stands_for_any_ending(self):
        for text in ("a leak", "it leaks", "leaking"):
            with self.subTest(text):
                self.assertTrue(has_word(text, ["leak*"]))
        self.assertFalse(has_word("bleak", ["leak*"]))

    def test_two_words_in_a_row(self):
        self.assertTrue(has_word("I'm locked out!", ["locked out"]))
        self.assertFalse(has_word("The door is locked. Out there it rains.", ["locked out"]))


class Route(unittest.TestCase):
    def test_the_mailbox_decides_before_the_words(self):
        self.assertEqual(route(RULES, "repairs@wrenfield.example", "my rent"), ("repairs", ["rent"]))

    def test_all_rules_that_fit_give_tags(self):
        self.assertEqual(route(RULES, "office@wrenfield.example", "keys for the tap"), ("repairs", ["water", "keys"]))

    def test_a_rule_can_give_tags_and_no_team(self):
        self.assertEqual(route(RULES, "office@wrenfield.example", "a key"), ("office", ["keys"]))

    def test_urgent_is_what_the_resident_writes(self):
        self.assertTrue(urgent(RULES, case(subject="Smell of gas")))
        self.assertFalse(urgent(RULES, case(messages=[message("2026-03-02", "note", "not gas, I checked")])))
