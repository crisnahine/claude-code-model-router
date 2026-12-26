import unittest

from cairn.shared.slugs import slug


class Slugs(unittest.TestCase):
    def test_the_example_of_the_page(self):
        self.assertEqual(slug("Miller's Dale & the Long Causey"), "millers-dale-and-the-long-causey")

    def test_letters(self):
        self.assertEqual(slug("Blåhø, Norðadal, Łysa, Straße, Þing, Cœur, Ærø, Café"),
                         "blaho-nordadal-lysa-strasse-thing-coeur-aero-cafe")

    def test_other_ways_to_write_a_character(self):
        self.assertEqual(slug("ﬁve km²"), "five-km2")

    def test_both_apostrophes_vanish(self):
        self.assertEqual(slug("Drovers' and Miller’s"), "drovers-and-millers")

    def test_a_row_of_other_characters_is_one_hyphen_and_none_at_the_ends(self):
        self.assertEqual(slug(" -- wp_04: the ford (deep)!"), "wp-04-the-ford-deep")

    def test_the_limit(self):
        self.assertEqual(slug("green road", 10), "green-road")
        self.assertEqual(slug("green road", 8), "green-ro")
        self.assertEqual(slug("green road", limit=6), "green")

    def test_nothing_left(self):
        self.assertEqual(slug("?!"), "")
