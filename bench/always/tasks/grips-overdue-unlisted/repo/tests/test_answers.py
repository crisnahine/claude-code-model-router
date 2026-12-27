import unittest

from tests.helpers import NewBook


class Answers(unittest.TestCase):
    def setUp(self):
        self.book = NewBook(self)
        self.book.enter("2026-11-01T07:00", "fitted", "G-1", "north")
        self.book.enter("2026-11-01T07:00", "fitted", "S-1", "north")
        self.book.enter("2026-11-01T16:00", "run", "north", "6:30")

    def test_due(self):
        self.assertEqual(self.book("due"), "G-1    grip    North Chair    6:30 h since the test, 3:30 h left")
        self.book.enter("2026-11-02T16:00", "run", "north", "4:45")
        self.assertEqual(self.book("due"), "G-1    grip    North Chair    11:15 h since the test, 1:15 h over")
        self.assertEqual(self.book("due", "--within", "0", "--on", "2026-11-01"), "Nothing is due")

    def test_a_test_that_passes(self):
        self.book.enter("2026-11-02T10:00", "tested", "G-1", "pass")
        self.book.enter("2026-11-02T16:00", "run", "north", "1:05")
        self.assertEqual(self.book("card", "G-1"), "2026-11-01 07:00  fitted on North Chair (entered %s)\n"
                         "2026-11-02 10:00  tested, pass (entered %s)\n"
                         "G-1 is on North Chair, 1:05 h since the test, 7:35 h in all" % ((self.entered(),) * 2))

    def test_a_test_that_fails(self):
        self.book.enter("2026-11-02T10:00", "tested", "G-1", "fail")
        self.assertEqual(self.book("due"), "G-1    grip    North Chair    failed its test on 2026-11-02")

    def test_in_the_store(self):
        self.book.enter("2026-11-02T10:00", "removed", "G-1")
        self.book.enter("2026-11-02T16:00", "run", "north", "8:00")
        self.assertEqual(self.book("card", "G-1").splitlines()[-1], "G-1 is in the store, 6:30 h since the test, 6:30 h in all")
        self.assertEqual(self.book("due"), "Nothing is due")

    def test_voided(self):
        number = self.book.enter("2026-11-02T16:00", "run", "north", "70:00").split()[-1]
        self.assertEqual(self.book("hours"), "North Chair    76:30 h\nLake Gondola   0:00 h")
        self.book.enter("2026-11-03T09:00", "void", number)
        self.assertEqual(self.book("hours"), "North Chair    6:30 h\nLake Gondola   0:00 h")

    def test_mistakes(self):
        for words in (["void", "99"], ["run", "south", "1:00"], ["fitted", "G-9", "north"], ["run", "north", "1:75"]):
            self.assertRegex(self.book.enter("2026-11-03T09:00", *words), "^1: ropeyard: ")
        self.assertRegex(self.book("due", "--on", "2026-13-01"), "^1: ropeyard: ")

    def entered(self):
        from ropeyard.times import now
        return now()[:10]


if __name__ == "__main__":
    unittest.main()
