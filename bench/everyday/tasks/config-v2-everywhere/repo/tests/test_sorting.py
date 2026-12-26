import datetime as dt
import unittest

from jobs import sorting


def parcel(zone, kg, service="standard", ref="P1"):
    return {"ref": ref, "zone": zone, "service": service, "kg": kg}


class SortingTest(unittest.TestCase):
    def test_same_day_goes_first(self):
        self.assertEqual(sorting.load("production").chute(parcel("GB-SCT", "3", "same-day")), 1)

    def test_a_zone_that_no_rule_names(self):
        self.assertEqual(sorting.load("development").chute(parcel("GB-IOW", "3")), 40)

    def test_a_full_chute_passes_the_rest_on(self):
        parcels = [parcel("GB-LDN", "1", ref=f"P{n}") for n in range(5)]
        plan = sorting.load("staging").wave(parcels)
        self.assertEqual([chute for _, chute in plan], [2, 2, 2, 41, 41])

    def test_waves_follow_each_other(self):
        first = dt.datetime(2026, 11, 2, 6, 0)
        self.assertEqual(sorting.load("development").wave_starts(first, 2), [first, dt.datetime(2026, 11, 2, 6, 46, 30)])


if __name__ == "__main__":
    unittest.main()
