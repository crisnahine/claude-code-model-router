import unittest

from packroom import money
from packroom.parcels import Parcel, Shipment
from tests.helpers import NOVEMBER, parcel


class Sides(unittest.TestCase):
    def test_in_any_order(self):
        for sides in ((80, 30, 40), (30, 40, 80), (40, 80, 30)):
            box = Parcel(1000, *sides)
            self.assertEqual(box.sides, (80, 40, 30))
            self.assertEqual(box.longest_cm, 80)
            self.assertEqual(box.girth_cm, 220)

    def test_nothing_weighs_nothing(self):
        with self.assertRaises(ValueError):
            Parcel(0, 10, 10, 10)


class Volume(unittest.TestCase):
    def test_by_the_divisor_of_the_card(self):
        box = Parcel(1000, 60, 40, 30)
        self.assertEqual(box.volumetric_g(5000), 14_400)
        self.assertEqual(box.volumetric_g(3000), 24_000)

    def test_a_fraction_of_a_gram_counts(self):
        self.assertEqual(Parcel(1000, 11, 11, 11).volumetric_g(5000), 267)


class Shipments(unittest.TestCase):
    def test_unknown_words_are_errors(self):
        with self.assertRaises(ValueError):
            Shipment(NOVEMBER, "NL", "5911 CT", (parcel("1"),), options=frozenset({"express"}))
        with self.assertRaises(ValueError):
            Shipment(NOVEMBER, "NL", "5911 CT", (parcel("1"),), contents=frozenset({"knives"}))
        with self.assertRaises(ValueError):
            Shipment(NOVEMBER, "NL", "5911 CT", ())

    def test_weight_of_all_parcels(self):
        self.assertEqual(Shipment(NOVEMBER, "NL", "5911 CT", (parcel("1.25"), parcel("3"))).weight_g, 4250)


class Percent(unittest.TestCase):
    def test_half_a_cent_goes_up(self):
        self.assertEqual(money.percent(50, "1"), 1)
        self.assertEqual(money.percent(250, "1"), 3)
        self.assertEqual(money.percent(249, "1"), 2)

    def test_rates_with_decimals(self):
        self.assertEqual(money.percent(1090, "12.25"), 134)
        self.assertEqual(money.percent(0, "12.25"), 0)

    def test_no_floats(self):
        with self.assertRaises(TypeError):
            money.percent(1000, 12.25)


class Euros(unittest.TestCase):
    def test_both_ways(self):
        for cents, text in ((0, "0.00"), (7, "0.07"), (1234, "12.34"), (100000, "1000.00")):
            self.assertEqual(money.euros(cents), text)
            self.assertEqual(money.from_euros(text), cents)

    def test_below_zero(self):
        self.assertEqual(money.euros(-250), "-2.50")

    def test_a_fraction_of_a_cent_is_an_error(self):
        with self.assertRaises(ValueError):
            money.from_euros("1.005")


if __name__ == "__main__":
    unittest.main()
