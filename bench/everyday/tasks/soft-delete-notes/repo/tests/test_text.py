import unittest

from notebox import text


class Words(unittest.TestCase):
    def test_small_letters_and_no_small_words(self):
        self.assertEqual(text.words("The Boiler", "is off: don't touch it"), {"boiler", "off", "don't", "touch"})

    def test_other_alphabets(self):
        self.assertEqual(text.words("Küche über-füllt"), {"küche", "über", "füllt"})


class Tags(unittest.TestCase):
    def test_a_tag_begins_with_a_letter(self):
        self.assertEqual(text.tags("#Frost at bench #12, see a#b and #slow-seeds."), {"frost", "slow-seeds"})


class Links(unittest.TestCase):
    def test_titles_in_double_brackets(self):
        self.assertEqual(text.links("[[Boiler]], [[ Seed  orders ]], [[]] and [not one]"), {"Boiler", "Seed orders"})


class FirstLine(unittest.TestCase):
    def test_the_first_that_says_something(self):
        self.assertEqual(text.first_line("\n  \n Ring Hollis \nthen wait"), "Ring Hollis")
        self.assertEqual(text.first_line(""), "")

    def test_a_long_one_is_cut(self):
        self.assertEqual(text.first_line("ivy " * 30), ("ivy " * 30)[:69].rstrip() + "...")
