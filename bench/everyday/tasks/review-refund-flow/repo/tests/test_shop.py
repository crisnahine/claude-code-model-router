import unittest

from shop import catalog, ledger, money, orders, stock
from shop.errors import BadRequest, Conflict, NotFound
from shop.pricing import Discount
from tests.support import ShopCase


class Amounts(unittest.TestCase):
    def test_share_rounds_down(self):
        self.assertEqual(money.share(1000, 1, 3), 333)
        self.assertEqual(money.share(1000, 2, 3), 666)
        self.assertEqual(money.share(1000, 3, 3), 1000)

    def test_share_refuses_more_than_the_whole(self):
        with self.assertRaises(ValueError):
            money.share(1000, 4, 3)

    def test_spread_adds_up(self):
        self.assertEqual(money.spread(100, [1, 1, 1]), [34, 33, 33])
        self.assertEqual(money.spread(5, [0, 0]), [0, 0])

    def test_format(self):
        self.assertEqual(money.format_amount(123456, "EUR"), "\u20ac1,234.56")
        self.assertEqual(money.format_amount(-5, "GBP"), "-\u00a30.05")

    def test_parse(self):
        self.assertEqual([money.parse_amount(text) for text in ("12", "12.5", " 12.50 ")], [1200, 1250, 1250])
        for text in ("", "-1", "1.234", "1,5"):
            with self.assertRaises(ValueError):
                money.parse_amount(text)


class Searching(ShopCase):
    def test_every_word_has_to_be_in_the_title(self):
        self.assertEqual([p.sku for p in catalog.search(self.conn, "desk la")], ["LAMP-3"])
        self.assertEqual(catalog.search(self.conn, "desk mug"), [])

    def test_a_percent_sign_is_a_character(self):
        self.assertEqual(catalog.search(self.conn, "%"), [])

    def test_a_withdrawn_product_is_gone(self):
        catalog.withdraw(self.conn, "MUG-7")
        with self.assertRaises(NotFound):
            catalog.find(self.conn, "MUG-7")
        self.assertEqual(stock.level(self.conn, "MUG-7"), 20)


class RunningLow(ShopCase):
    def test_at_the_mark_or_below(self):
        stock.take(self.conn, "MUG-7", 15, "order-90")
        stock.take(self.conn, "LAMP-3", 14, "order-91")
        self.assertEqual(stock.running_low(self.conn), [("MUG-7", "Stoneware mug", 5)])


class Placing(ShopCase):
    def test_a_line_keeps_what_was_paid_after_the_discount(self):
        order = self.paid_order(("KETTLE-1", 1), ("MUG-7", 3), discount=Discount("HELLO10", percent=10))
        self.assertEqual([line.paid for line in order.lines], [3060, 3375])
        self.assertEqual(order.shipping_paid, 495)
        self.assertEqual(order.total, 6930)

    def test_shipping_is_free_from_75_euros_on(self):
        self.assertEqual(self.paid_order(("LAMP-3", 1)).shipping_paid, 0)
        self.assertEqual(self.paid_order(("LAMP-3", 1), service="express").shipping_paid, 1290)

    def test_a_basket_has_each_product_once(self):
        with self.assertRaises(BadRequest):
            orders.place(self.conn, self.customer, [("MUG-7", 1), ("MUG-7", 2)], "EUR")


class Paying(ShopCase):
    def test_takes_stock_and_books_the_sale(self):
        order = self.paid_order(("MUG-7", 4))
        self.assertEqual(stock.level(self.conn, "MUG-7"), 16)
        self.assertEqual(
            ledger.entries(self.conn, f"order-{order.id}"),
            [("bank:paywick", 5495), ("sales:goods", -5000), ("sales:shipping", -495)],
        )

    def test_an_order_is_paid_once(self):
        order = self.paid_order(("MUG-7", 1))
        with self.assertRaises(Conflict):
            orders.mark_paid(self.conn, order.id, "ch_again")

    def test_more_than_there_is(self):
        order_id = orders.place(self.conn, self.customer, [("MUG-7", 21)], "EUR")
        with self.assertRaises(Conflict):
            orders.mark_paid(self.conn, order_id, "ch_x")
        self.assertEqual(orders.load(self.conn, order_id).status, "new")


class Cancelling(ShopCase):
    def test_only_before_dispatch(self):
        order = self.paid_order(("MUG-7", 1))
        orders.request_cancel(self.conn, order.id)
        self.assertEqual(orders.in_status(self.conn, "cancel_requested"), [order.id])
        sent = self.delivered_order(("MUG-7", 1))
        with self.assertRaises(Conflict):
            orders.request_cancel(self.conn, sent.id)
