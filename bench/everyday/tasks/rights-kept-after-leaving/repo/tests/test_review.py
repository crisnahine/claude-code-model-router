import unittest

from gatehouse import review
from gatehouse.directory import Directory
from tests.helpers import START, firm


class Why(unittest.TestCase):
    def setUp(self):
        self.directory = Directory.from_dict(firm())

    def test_every_reason(self):
        self.assertEqual(review.why(self.directory, "cleo", "tools", START), [
            {"role": "editor", "granted_on": "tools", "through": ["night", "crew"]},
            {"role": "reader", "granted_on": "plans", "through": ["night", "crew", "site"]}])

    def test_guests_and_closed_folders(self):
        self.assertEqual(review.why(self.directory, "gil", "plans", START), [])
        self.assertEqual(review.why(self.directory, "ann", "safe", START), [])

    def test_an_end(self):
        self.directory.put_member("office", "gil", START + 5)
        self.assertEqual(len(review.why(self.directory, "gil", "top", START + 4)), 1)
        self.assertEqual(review.why(self.directory, "gil", "top", START + 5), [])

    def test_text(self):
        self.assertEqual(review.text(self.directory, "cleo", "safe", START), "reader by the grant on safe: cleo in person\n")
        self.assertEqual(review.text(self.directory, "ben", "plans", START),
                         "reader by the grant on plans: ben > crew > site\n")
        self.assertEqual(review.text(self.directory, "ben", "safe", START), "ben has no role on safe\n")


if __name__ == "__main__":
    unittest.main()
