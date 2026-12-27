import unittest

from shedbook import values
from shedbook.errors import UsageError

KINDS = ["standard", "concession", "group"]


class Names(unittest.TestCase):
    def test_spaces_and_capitals_do_not_count(self):
        self.assertEqual(values.names("Group, STANDARD ", KINDS, "--kind"), ["standard", "group"])

    def test_mistakes(self):
        for text, message in (("groups", "there is no 'groups', only standard, concession, group"),
                              ("group,,standard", "there is an empty name in 'group,,standard'"),
                              ("group,", "there is an empty name in 'group,'"),
                              ("", "there is an empty name in ''"),
                              ("group,Group", "'group' is there twice")):
            with self.subTest(text), self.assertRaises(UsageError) as caught:
                values.names(text, KINDS, "--kind")
            self.assertEqual(str(caught.exception), f"--kind: {message}")


class WholeNumbers(unittest.TestCase):
    def test_in_its_limits(self):
        self.assertEqual(values.whole_number("28", "--days", 1, 28), 28)
        for text in ("0", "29", "-1", "3.5", "a week", ""):
            with self.subTest(text), self.assertRaisesRegex(UsageError, "from 1 to 28"):
                values.whole_number(text, "--days", 1, 28)
