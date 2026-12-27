import unittest

from cairn.headings import anchors


class Anchors(unittest.TestCase):
    def test_one_for_each_heading(self):
        self.assertEqual(anchors(["Is it a good idea?", "How to do it"]), ["is-it-a-good-idea", "how-to-do-it"])

    def test_the_same_heading_again(self):
        self.assertEqual(anchors(["Gates", "Bags", "Gates", "gates"]), ["gates", "bags", "gates-2", "gates-3"])

    def test_no_headings(self):
        self.assertEqual(anchors([]), [])
