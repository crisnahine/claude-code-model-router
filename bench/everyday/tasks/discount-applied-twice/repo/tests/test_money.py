import unittest

from orderdesk import money
from orderdesk.errors import DeskError


class Money(unittest.TestCase):
    def test_amounts_as_the_desk_types_them(self):
        self.assertEqual([money.parse(text) for text in ("12", "12.50", "0.05")], [1200, 1250, 5])
        for text in ("12.5", "12,50", "-3", ""):
            self.assertRaises(DeskError, money.parse, text)

    def test_amounts_as_we_print_them(self):
        self.assertEqual([money.show(cents) for cents in (1250, 5, -1000)], ["12.50", "0.05", "-10.00"])

    def test_half_a_cent_goes_up(self):
        self.assertEqual(money.less(890, 7), 828)
        self.assertEqual(money.less(250, 5), 238)
        self.assertEqual(money.share(1250, 5), 63)
