import unittest

from rackbook.book import Book, Refused

RACKS = {"A1": {"arms": 12, "carries": 500}, "B1": {"arms": 6, "carries": 200}}


def lying(book, rack):
    return {int(arm): number for arm, number in book.arms.get(rack, {}).items()}


class Put(unittest.TestCase):
    def setUp(self):
        self.book = Book(RACKS)

    def test_a_bundle_lies_on_an_arm_for_each_metre_begun(self):
        self.book.put("P1", 3200, 900, "A1", 4)
        self.assertEqual(lying(self.book, "A1"), {4: "P1", 5: "P1", 6: "P1", 7: "P1"})

    def test_a_short_one_lies_on_two(self):
        self.book.put("P1", 900, 90, "A1", 1)
        self.assertEqual(lying(self.book, "A1"), {1: "P1", 2: "P1"})

    def test_a_taken_arm_is_refused(self):
        self.book.put("P1", 3000, 900, "A1", 4)
        with self.assertRaisesRegex(Refused, "P1 lies on arm 6 of A1"):
            self.book.put("P2", 2000, 100, "A1", 6)
        self.assertNotIn("P2", self.book.bundles)

    def test_nothing_hangs_over_the_end(self):
        for arm in (0, 11):
            with self.assertRaises(Refused):
                self.book.put("P1", 3000, 900, "A1", arm)

    def test_weight_is_shared_by_the_arms(self):
        self.book.put("P1", 2000, 400, "B1", 1)
        with self.assertRaisesRegex(Refused, "carries 200 kg"):
            self.book.put("P2", 2000, 401, "B1", 3)


class Moves(unittest.TestCase):
    def setUp(self):
        self.book = Book(RACKS)
        self.book.put("P1", 3000, 600, "A1", 1)
        self.book.put("P2", 2000, 300, "A1", 6)

    def test_take(self):
        self.book.take("P1")
        self.assertEqual(lying(self.book, "A1"), {6: "P2", 7: "P2"})
        self.book.put("P1", 1000, 100, "B1", 1)

    def test_shift_to_another_rack(self):
        self.book.shift("P1", "B1", 2)
        self.assertEqual(lying(self.book, "A1"), {6: "P2", 7: "P2"})
        self.assertEqual(lying(self.book, "B1"), {2: "P1", 3: "P1", 4: "P1"})

    def test_shift_within_a_rack(self):
        self.book.shift("P1", "A1", 9)
        self.assertEqual(lying(self.book, "A1"), {6: "P2", 7: "P2", 9: "P1", 10: "P1", 11: "P1"})

    def test_a_refused_shift_changes_nothing(self):
        with self.assertRaises(Refused):
            self.book.shift("P1", "A1", 5)
        self.assertEqual(self.book.where("P1"), "A1, arms 1 to 3")

    def test_swap(self):
        self.book.swap("P1", "P2")
        self.assertEqual(lying(self.book, "A1"), {1: "P2", 2: "P2", 6: "P1", 7: "P1", 8: "P1"})

    def test_a_swap_onto_a_third_bundle_is_refused(self):
        self.book.put("P3", 1000, 100, "A1", 8)
        with self.assertRaisesRegex(Refused, "P3 lies on arm 8"):
            self.book.swap("P1", "P2")

    def test_undo_goes_back_step_by_step(self):
        self.book.shift("P2", "B1", 1)
        self.book.take("P1")
        self.assertEqual(self.book.undo(), "take")
        self.assertEqual(self.book.where("P1"), "A1, arms 1 to 3")
        self.assertEqual(self.book.undo(), "shift")
        self.assertEqual(lying(self.book, "A1"), {1: "P1", 2: "P1", 3: "P1", 6: "P2", 7: "P2"})
        self.book.undo()
        self.book.undo()
        self.assertEqual((self.book.bundles, self.book.arms), ({}, {}))
        with self.assertRaises(Refused):
            self.book.undo()


if __name__ == "__main__":
    unittest.main()
