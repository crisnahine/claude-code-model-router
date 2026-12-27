import unittest
from datetime import date

from quotabook.book import QuotaBook
from quotabook.errors import NoQuota, OverQuota, StockClosed, SwapsOver

MARCH, APRIL, MAY = date(2026, 3, 10), date(2026, 4, 20), date(2026, 5, 30)


class BookCase(unittest.TestCase):
    def setUp(self):
        self.book = QuotaBook(2026, {("DM-1", "cod"): 1000, ("DM-2", "cod"): 990, ("DM-1", "ling"): 500, ("DM-3", "cod"): 0})

    def lefts(self, stock="cod"):
        """What DM-1, DM-2 and DM-3 have left."""
        return tuple(self.book.left(vessel, stock) for vessel in ("DM-1", "DM-2", "DM-3"))

    def weights(self, **chosen):
        return [entry.kg for entry in self.book.entries(**chosen)]


class Making(unittest.TestCase):
    def test_the_quotas_are_a_copy(self):
        quotas = {("DM-1", "cod"): 1000}
        book = QuotaBook(2026, quotas)
        quotas["DM-1", "cod"] = 5
        quotas["DM-2", "cod"] = 700
        self.assertEqual(book.left("DM-1", "cod"), 1000)
        self.assertEqual(book.left("DM-2", "cod"), 0)
        self.assertEqual(book.carry_over(), {("DM-1", "cod"): 100})


class LiveWeight(BookCase):
    def live(self, vessel, stock, kg, form):
        number = self.book.land(MARCH, vessel, stock, kg, form)
        return [entry.live for entry in self.book.entries() if entry.number == number][0]

    def test_whole_is_what_the_scale_shows(self):
        self.assertEqual(self.live("DM-1", "cod", 101, "whole"), 101)

    def test_a_part_of_a_kilogram_counts_as_one(self):
        self.assertEqual(self.live("DM-1", "cod", 101, "gutted"), 119)  # 118.17
        self.assertEqual(self.live("DM-1", "cod", 103, "gutted"), 121)  # 120.51
        self.assertEqual(self.lefts()[0], 760)

    def test_without_a_part_nothing_is_added(self):
        self.assertEqual(self.live("DM-1", "cod", 100, "gutted"), 117)
        self.assertEqual(self.live("DM-1", "ling", 100, "headed"), 133)

    def test_the_factor_depends_on_stock_and_form(self):
        self.assertEqual(self.live("DM-1", "cod", 10, "headed"), 17)
        self.assertEqual(self.live("DM-1", "ling", 50, "gutted"), 57)
        self.assertEqual(self.live("DM-1", "monkfish", 10, "headed"), 30)


class WithQuota(BookCase):
    def test_a_landing_is_taken_off(self):
        self.book.land(MARCH, "DM-1", "cod", 400)
        self.book.land(APRIL, "DM-1", "cod", 100, "gutted")
        self.assertEqual(self.lefts(), (483, 990, 0))
        self.assertEqual(self.book.left("DM-1", "ling"), 500)

    def test_five_per_cent_over(self):
        self.book.land(MARCH, "DM-1", "cod", 900)
        self.book.land(MARCH, "DM-1", "cod", 150)
        self.assertEqual(self.lefts()[0], -50)
        with self.assertRaises(OverQuota):
            self.book.land(MARCH, "DM-1", "cod", 1)
        self.assertEqual(self.weights(), [900, 150])
        self.assertEqual(self.lefts()[0], -50)

    def test_one_kilogram_more_than_that(self):
        with self.assertRaises(OverQuota):
            self.book.land(MARCH, "DM-1", "cod", 1051)
        self.assertEqual(self.book.entries(), [])
        self.assertEqual(self.lefts()[0], 1000)

    def test_a_part_of_a_kilogram_over_is_not_allowed(self):
        with self.assertRaises(OverQuota):
            self.book.land(MARCH, "DM-2", "cod", 1040)
        self.book.land(MARCH, "DM-2", "cod", 1039)
        self.assertEqual(self.lefts()[1], -49)

    def test_five_per_cent_of_the_quota_with_swaps(self):
        self.book.swap(MARCH, "DM-1", "DM-2", "cod", 500)
        with self.assertRaises(OverQuota):
            self.book.land(MARCH, "DM-1", "cod", 526)
        self.book.land(MARCH, "DM-1", "cod", 525)
        with self.assertRaises(OverQuota):
            self.book.land(MARCH, "DM-2", "cod", 1565)
        self.book.land(MARCH, "DM-2", "cod", 1564)  # 1490 and 74
        self.assertEqual(self.lefts(), (-25, -74, 0))

    def test_landings_of_later_days_count(self):
        self.book.land(MAY, "DM-1", "cod", 1000)
        with self.assertRaises(OverQuota):
            self.book.land(MARCH, "DM-1", "cod", 51)
        self.book.land(MARCH, "DM-1", "cod", 50)
        self.assertEqual(self.weights(), [50, 1000])

    def test_the_landings_of_another_vessel_do_not(self):
        self.book.land(MARCH, "DM-1", "cod", 1000)
        self.book.land(MARCH, "DM-2", "cod", 900)
        self.assertEqual(self.lefts(), (0, 90, 0))

    def test_a_quota_of_nothing_is_a_quota(self):
        with self.assertRaises(OverQuota):
            self.book.land(MARCH, "DM-3", "cod", 1)
        self.assertEqual(self.book.entries(), [])
        self.book.swap(MARCH, "DM-1", "DM-3", "cod", 20)
        self.book.land(MARCH, "DM-3", "cod", 21)
        self.assertEqual(self.lefts(), (980, 990, -1))


class ByCatch(BookCase):
    def test_up_to_fifty_kilograms(self):
        self.book.land(MARCH, "DM-3", "ling", 50)
        with self.assertRaises(NoQuota):
            self.book.land(MARCH, "DM-3", "ling", 1)
        with self.assertRaises(NoQuota):
            self.book.land(MARCH, "DM-2", "ling", 51)
        self.assertEqual(self.weights(), [50])
        self.assertTrue(self.book.entries()[0].bycatch)

    def test_in_several_landings_of_a_day(self):
        self.book.land(MARCH, "DM-3", "ling", 20)
        self.book.land(APRIL, "DM-3", "ling", 45)
        self.book.land(MARCH, "DM-3", "ling", 30)
        with self.assertRaises(NoQuota):
            self.book.land(MARCH, "DM-3", "ling", 1)
        self.assertEqual(self.weights(), [20, 30, 45])

    def test_live_weight_counts(self):
        with self.assertRaises(NoQuota):
            self.book.land(MARCH, "DM-3", "ling", 44, "gutted")  # 50.16
        self.book.land(MARCH, "DM-3", "ling", 43, "gutted")  # 49.02
        self.assertEqual([entry.live for entry in self.book.entries()], [50])
        with self.assertRaises(NoQuota):
            self.book.land(MARCH, "DM-3", "ling", 1)

    def test_each_vessel_and_each_stock_has_its_own(self):
        self.book.land(MARCH, "DM-3", "ling", 50)
        self.book.land(MARCH, "DM-3", "hake", 50)
        self.book.land(MARCH, "DM-2", "ling", 50)
        self.assertEqual(self.weights(), [50, 50, 50])

    def test_nobody_s_quota_is_touched(self):
        self.book.land(MARCH, "DM-3", "ling", 50)
        self.assertEqual((self.lefts(), self.lefts("ling")), ((1000, 990, 0), (500, 0, 0)))


class Closing(BookCase):
    def setUp(self):
        super().setUp()
        self.book.land(MARCH, "DM-1", "cod", 300)
        self.book.close("cod", APRIL)

    def test_the_last_day_is_a_day_as_usual(self):
        self.book.land(APRIL, "DM-1", "cod", 200)
        self.assertEqual(self.lefts()[0], 500)

    def test_by_catch_from_the_next_day_on(self):
        day = date(2026, 4, 21)
        self.book.land(day, "DM-1", "cod", 30)
        self.book.land(day, "DM-1", "cod", 20)
        with self.assertRaises(StockClosed):
            self.book.land(day, "DM-1", "cod", 1)
        self.book.land(MAY, "DM-1", "cod", 50)
        self.assertEqual([entry.bycatch for entry in self.book.entries()], [False, True, True, True])
        self.assertEqual(self.lefts()[0], 700)

    def test_without_quota(self):
        self.book.land(MAY, "DM-4", "cod", 50)
        with self.assertRaises(StockClosed):
            self.book.land(MAY, "DM-4", "cod", 1)

    def test_other_stocks_go_on(self):
        self.book.land(MAY, "DM-1", "ling", 400)
        self.assertEqual(self.book.left("DM-1", "ling"), 100)

    def test_what_was_entered_before_stays(self):
        self.book.land(MAY, "DM-1", "ling", 400)
        self.book.close("ling", APRIL)
        self.assertEqual(self.book.left("DM-1", "ling"), 100)
        self.assertEqual([entry.bycatch for entry in self.book.entries(stock="ling")], [False])


class WhatIsNoLanding(BookCase):
    def test_a_day_outside_the_year(self):
        for day in (date(2025, 12, 31), date(2027, 1, 1)):
            with self.subTest(day), self.assertRaises(ValueError):
                self.book.land(day, "DM-1", "cod", 10)
        self.book.land(date(2026, 1, 1), "DM-1", "cod", 10)
        self.book.land(date(2026, 12, 31), "DM-1", "cod", 11)
        self.assertEqual(self.weights(), [10, 11])

    def test_less_than_a_kilogram(self):
        for kg in (0, -3):
            with self.subTest(kg), self.assertRaises(ValueError):
                self.book.land(MARCH, "DM-1", "cod", kg)
        self.book.land(MARCH, "DM-1", "cod", 1)
        self.assertEqual(self.weights(), [1])

    def test_an_unknown_stock_or_form(self):
        with self.assertRaises(ValueError):
            self.book.land(MARCH, "DM-1", "turnips", 10)
        with self.assertRaises(ValueError):
            self.book.land(MARCH, "DM-1", "cod", 10, "smoked")
        self.assertEqual(self.book.entries(), [])


class Corrections(BookCase):
    def test_another_weight(self):
        number = self.book.land(MARCH, "DM-1", "cod", 400, "gutted")
        self.book.correct(number, 300)
        entry, = self.book.entries()
        self.assertEqual(entry[1:], (MARCH, "DM-1", "cod", 300, "gutted", 351, False))
        self.assertEqual(entry.number, number)
        self.assertEqual(self.lefts()[0], 649)

    def test_the_old_weight_makes_room(self):
        number = self.book.land(MARCH, "DM-1", "cod", 1000)
        self.book.correct(number, 1050)
        with self.assertRaises(OverQuota):
            self.book.correct(number, 1051)
        self.assertEqual(self.weights(), [1050])
        self.assertEqual(self.lefts()[0], -50)

    def test_by_catch(self):
        self.book.land(MARCH, "DM-3", "ling", 20)
        number = self.book.land(MARCH, "DM-3", "ling", 30)
        with self.assertRaises(NoQuota):
            self.book.correct(number, 31)
        self.book.correct(number, 29)
        self.assertEqual(self.weights(), [20, 29])

    def test_after_a_closing(self):
        number = self.book.land(MAY, "DM-1", "cod", 400)
        self.book.close("cod", APRIL)
        with self.assertRaises(StockClosed):
            self.book.correct(number, 51)
        self.assertEqual(self.lefts()[0], 600)
        self.book.correct(number, 50)
        self.assertEqual(self.lefts()[0], 1000)
        self.assertTrue(self.book.entries()[0].bycatch)

    def test_nothing_takes_it_out(self):
        number = self.book.land(MARCH, "DM-1", "cod", 400)
        self.book.correct(number, 0)
        self.assertEqual(self.book.entries(), [])
        self.assertEqual(self.lefts()[0], 1000)
        with self.assertRaises(KeyError):
            self.book.correct(number, 10)

    def test_less_than_nothing(self):
        number = self.book.land(MARCH, "DM-1", "cod", 400)
        with self.assertRaises(ValueError):
            self.book.correct(number, -1)
        self.assertEqual(self.weights(), [400])

    def test_a_number_that_was_never_there(self):
        with self.assertRaises(KeyError):
            self.book.correct("no such number", 10)


class Swaps(BookCase):
    def refused(self, error, *swap):
        before = self.lefts(), self.lefts("ling")
        with self.assertRaises(error):
            self.book.swap(*swap)
        self.assertEqual((self.lefts(), self.lefts("ling")), before)

    def test_it_moves(self):
        self.book.swap(MARCH, "DM-1", "DM-2", "cod", 300)
        self.assertEqual((self.lefts(), self.lefts("ling")), ((700, 1290, 0), (500, 0, 0)))

    def test_all_that_is_left_and_no_more(self):
        self.book.land(MARCH, "DM-1", "cod", 600)
        self.refused(OverQuota, MARCH, "DM-1", "DM-2", "cod", 401)
        self.book.swap(MARCH, "DM-1", "DM-2", "cod", 400)
        self.assertEqual(self.lefts(), (0, 1390, 0))

    def test_landings_of_later_days_count(self):
        self.book.land(MAY, "DM-1", "cod", 600)
        self.refused(OverQuota, MARCH, "DM-1", "DM-2", "cod", 401)

    def test_what_came_by_a_swap_stays(self):
        self.book.swap(MARCH, "DM-1", "DM-2", "cod", 500)
        self.refused(OverQuota, APRIL, "DM-2", "DM-1", "cod", 991)
        self.book.swap(APRIL, "DM-2", "DM-1", "cod", 600)
        self.refused(OverQuota, APRIL, "DM-2", "DM-1", "cod", 391)
        self.book.swap(APRIL, "DM-2", "DM-1", "cod", 390)
        self.assertEqual(self.lefts(), (1490, 500, 0))

    def test_what_was_given_of_another_stock_does_not_count(self):
        book = QuotaBook(2026, {(vessel, stock): 100 for vessel in ("DM-1", "DM-2") for stock in ("cod", "ling")})
        book.swap(MARCH, "DM-1", "DM-2", "cod", 80)
        book.swap(MARCH, "DM-1", "DM-2", "ling", 100)
        self.assertEqual((book.left("DM-1", "cod"), book.left("DM-1", "ling")), (20, 0))

    def test_both_need_quota(self):
        self.refused(NoQuota, MARCH, "DM-1", "DM-2", "ling", 10)
        self.refused(NoQuota, MARCH, "DM-1", "DM-4", "cod", 10)
        with self.assertRaises(NoQuota):
            self.book.swap(MARCH, "DM-4", "DM-1", "cod", 10)

    def test_the_last_day(self):
        self.refused(SwapsOver, date(2026, 12, 1), "DM-1", "DM-2", "cod", 10)
        self.book.swap(date(2026, 11, 30), "DM-1", "DM-2", "cod", 10)
        self.assertEqual(self.lefts(), (990, 1000, 0))

    def test_a_closed_stock(self):
        self.book.close("cod", APRIL)
        self.refused(StockClosed, date(2026, 4, 21), "DM-1", "DM-2", "cod", 10)
        self.book.swap(APRIL, "DM-1", "DM-2", "cod", 10)
        self.assertEqual(self.lefts(), (990, 1000, 0))

    def test_what_is_no_swap(self):
        self.refused(ValueError, date(2025, 11, 30), "DM-1", "DM-2", "cod", 10)
        self.refused(ValueError, MARCH, "DM-1", "DM-2", "cod", 0)
        self.refused(ValueError, MARCH, "DM-1", "DM-2", "cod", -10)
        self.refused(ValueError, MARCH, "DM-1", "DM-1", "cod", 10)


class Left(BookCase):
    def test_without_quota(self):
        self.assertEqual(self.book.left("DM-4", "cod"), 0)
        self.assertEqual(self.book.left("DM-4", "cod", MARCH), 0)

    def test_at_the_end_of_a_day(self):
        self.book.land(APRIL, "DM-1", "cod", 100)
        self.book.land(MAY, "DM-1", "cod", 40)
        self.book.swap(APRIL, "DM-1", "DM-2", "cod", 200)
        self.book.swap(MAY, "DM-2", "DM-1", "cod", 7)
        for day, first, second in ((date(2026, 4, 19), 1000, 990), (APRIL, 700, 1190), (date(2026, 5, 29), 700, 1190), (MAY, 667, 1183)):
            with self.subTest(day):
                self.assertEqual((self.book.left("DM-1", "cod", day), self.book.left("DM-2", "cod", day)), (first, second))


class Entries(BookCase):
    def setUp(self):
        super().setUp()
        self.numbers = [self.book.land(*landing) for landing in (
            (APRIL, "DM-2", "cod", 90), (APRIL, "DM-1", "cod", 80), (MAY, "DM-1", "ling", 70), (MARCH, "DM-1", "cod", 60),
            (APRIL, "DM-1", "ling", 85))]

    def test_by_day_and_then_as_entered(self):
        self.assertEqual(self.weights(), [60, 90, 80, 85, 70])
        first, second, third, fourth, fifth = self.numbers
        self.assertEqual([entry.number for entry in self.book.entries()], [fourth, first, second, fifth, third])
        self.assertEqual(len(set(self.numbers)), 5)

    def test_a_correction_changes_no_place(self):
        self.book.correct(self.numbers[0], 91)
        self.assertEqual(self.weights(), [60, 91, 80, 85, 70])

    def test_of_a_vessel_or_a_stock(self):
        self.assertEqual(self.weights(vessel="DM-1"), [60, 80, 85, 70])
        self.assertEqual(self.weights(stock="cod"), [60, 90, 80])
        self.assertEqual(self.weights(vessel="DM-1", stock="ling"), [85, 70])
        self.assertEqual(self.weights(vessel="DM-9"), [])

    def test_what_an_entry_has(self):
        self.book.land(MAY, "DM-3", "hake", 10, "headed")
        entry = self.book.entries()[-1]
        self.assertEqual((entry.day, entry.vessel, entry.stock, entry.kg, entry.form, entry.live, entry.bycatch),
                         (MAY, "DM-3", "hake", 10, "headed", 14, True))
        self.assertIs(self.book.entries("DM-1", "cod")[0].bycatch, False)

    def test_the_list_belongs_to_whoever_asked(self):
        self.book.entries().clear()
        self.assertEqual(self.weights(), [60, 90, 80, 85, 70])


class NextYear(BookCase):
    def test_no_more_than_a_tenth(self):
        self.book.land(MARCH, "DM-1", "cod", 901)
        self.assertEqual(self.book.carry_over(), {("DM-1", "cod"): 99, ("DM-2", "cod"): 99, ("DM-1", "ling"): 50, ("DM-3", "cod"): 0})

    def test_a_tenth_of_the_quota_with_swaps(self):
        self.book.swap(MARCH, "DM-1", "DM-2", "cod", 505)
        along = self.book.carry_over()
        self.assertEqual((along["DM-1", "cod"], along["DM-2", "cod"]), (49, 149))

    def test_what_is_over(self):
        self.book.land(MARCH, "DM-1", "cod", 1040)
        self.assertEqual(self.book.carry_over()["DM-1", "cod"], -40)


if __name__ == "__main__":
    unittest.main()
