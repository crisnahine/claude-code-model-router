import unittest

from cairn.measures import distance, minutes, walks_near
from tests.helpers import walk


class Times(unittest.TestCase):
    def test_the_example_of_the_page(self):
        self.assertEqual(minutes(walk(km=12, ascent=450)), 230)

    def test_a_hard_walk_takes_a_fifth_longer(self):
        self.assertEqual(minutes(walk(km=10, ascent=500)), 200)
        self.assertEqual(minutes(walk(km=10, ascent=500, grade="hard")), 240)


class Near(unittest.TestCase):
    def test_distance(self):
        self.assertAlmostEqual(distance(walk(lat=54.0, lon=-2.0), walk(lat=55.0, lon=-2.0)), 111.2, places=1)

    def test_three_at_most_and_the_nearest_first(self):
        others = [walk(n, f"Walk {n}", lat=54.412 + step) for n, step in ((2, .09), (3, .01), (4, .05), (5, .02), (6, .5))]
        self.assertEqual([found.number for found in walks_near([walk(1)] + others, walk(1))], [3, 5, 4])
