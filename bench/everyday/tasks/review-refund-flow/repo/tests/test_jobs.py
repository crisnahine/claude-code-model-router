import logging

from shop import notifications, stock
from shop.jobs import low_stock, runner, stuck_refunds
from shop.refunds import approval, service
from tests.support import NELL, ODO, ShopCase


class StuckRefunds(ShopCase):
    def test_over_a_day_old(self):
        service.refund_order(self.conn, self.gateway, self.delivered_order(("MUG-7", 2)).id, NELL)
        self.assertEqual(stuck_refunds.run(self.conn, self.gateway), 0)
        self.pass_time(hours=25)
        self.assertEqual(stuck_refunds.run(self.conn, self.gateway), 1)
        (_, subject, body), = notifications.waiting(self.conn)
        self.assertEqual(subject, "1 refunds are stuck")
        self.assertIn("\u20ac29.95", body)

    def test_the_day_starts_with_the_approval(self):
        refund = service.refund_order(self.conn, self.gateway, self.delivered_order(("LAMP-3", 3)).id, NELL)
        self.pass_time(hours=60)
        approval.approve(self.conn, self.gateway, refund.id, ODO)
        self.assertEqual(stuck_refunds.run(self.conn, self.gateway), 0)


class LowStock(ShopCase):
    def test_mails_the_buyers(self):
        stock.take(self.conn, "LAMP-3", 18, "order-90")
        self.assertEqual(low_stock.run(self.conn, self.gateway), 1)
        (_, _, body), = notifications.waiting(self.conn, "buying@larkmoor.example")
        self.assertEqual(body, "    2  LAMP-3  Desk lamp")


class Runner(ShopCase):
    def test_goes_on_after_a_job_that_broke(self):
        self.conn.execute("DROP TABLE refund_lines")
        self.conn.execute("ALTER TABLE refunds RENAME TO refunds_gone")
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.assertEqual(runner.run(self.conn, self.gateway, ["stuck_refunds", "low_stock"]), ["stuck_refunds"])
