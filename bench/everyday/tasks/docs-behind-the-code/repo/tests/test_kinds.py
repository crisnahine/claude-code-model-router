import unittest

from skerry import kinds


class Measures(unittest.TestCase):
    def test_reads_units_in_any_case(self):
        self.assertEqual(kinds.Size().read("3GiB"), 3 * kinds.GIB)
        self.assertEqual(kinds.Size().read("3 gib"), 3 * kinds.GIB)
        self.assertEqual(kinds.Duration().read("250ms"), 250)

    def test_a_bare_nought_needs_no_unit(self):
        self.assertEqual(kinds.Duration().read("0"), 0)

    def test_refuses_what_it_cannot_tell(self):
        for text in ("", "12", "1.5h", "-3s", "3 weeks", "h"):
            with self.subTest(text=text), self.assertRaises(kinds.BadValue):
                kinds.Duration().read(text)


class Words(unittest.TestCase):
    def test_switch(self):
        self.assertIs(kinds.Switch().read("Yes"), True)
        self.assertIs(kinds.Switch().read("off"), False)
        with self.assertRaises(kinds.BadValue):
            kinds.Switch().read("maybe")

    def test_choice(self):
        colour = kinds.Choice("red", "green")
        self.assertEqual(colour.read("GREEN"), "green")
        with self.assertRaisesRegex(kinds.BadValue, "red, green"):
            colour.read("blue")


class Lists(unittest.TestCase):
    def test_networks_stay_as_written(self):
        self.assertEqual(kinds.Networks().read("10.1.0.0/16,  2001:db8::1 ,"), ("10.1.0.0/16", "2001:db8::1"))

    def test_a_wrong_network_is_named(self):
        with self.assertRaisesRegex(kinds.BadValue, "10.1.0.0/99"):
            kinds.Networks().read("127.0.0.1, 10.1.0.0/99")


if __name__ == "__main__":
    unittest.main()
