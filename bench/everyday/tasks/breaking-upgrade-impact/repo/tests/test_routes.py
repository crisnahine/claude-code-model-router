import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]

import fake_quillcache  # noqa: E402

fake_quillcache.install()

from pellworth.delivery.models import Stop, Van  # noqa: E402
from pellworth.delivery.routes import distance_km, load_vans, order_stops, roads_changed  # noqa: E402

NEAR, FAR = (52.78, -1.21), (52.90, -1.40)


class Routes(unittest.TestCase):
    def test_a_distance_is_the_same_both_ways(self):
        self.assertEqual(distance_km(NEAR, FAR), distance_km(FAR, NEAR))
        self.assertGreaterEqual(roads_changed(), 1)

    def test_the_hour_comes_before_the_distance(self):
        stops = [Stop("far", FAR, 9), Stop("near", NEAR, 18), Stop("also near", NEAR, 9)]
        self.assertEqual([stop.order_id for stop in order_stops(stops)], ["also near", "far", "near"])

    def test_a_full_van_goes(self):
        stops = [Stop("a", NEAR, 9, 3), Stop("b", FAR, 9, 2)]
        rounds = load_vans(stops, [Van(1, "PW26 AAA", 4), Van(2, "PW26 AAB", 4)])
        self.assertEqual({driver: len(mine) for driver, mine in rounds.items()}, {1: 1, 2: 1})

    def test_too_few_vans(self):
        with self.assertRaises(ValueError):
            load_vans([Stop("a", NEAR, 9, 9)], [Van(1, "PW26 AAA", 4)])


if __name__ == "__main__":
    unittest.main()
