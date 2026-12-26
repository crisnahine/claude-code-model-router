from shop import daily_report, ledger, stock
from shop.refunds import service, webhooks
from tests.support import NELL, START, ShopCase


class Daily(ShopCase):
    def test_counts_what_succeeded_that_day(self):
        order = self.delivered_order(("MUG-7", 2))
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL)
        service.refund_order(self.conn, self.gateway, self.delivered_order(("LAMP-3", 3)).id, NELL)
        webhooks.handle(self.conn, {"reference": f"refund-{refund.id}", "status": "succeeded"})
        text = daily_report.report(self.conn, START.date()).split("GBP")[0]
        self.assertEqual(
            [line.split() for line in text.splitlines()[3:]],
            [
                ["orders", "placed", "2", "\u20ac292.00"],
                ["refunds", "succeeded", "1", "\u20ac25.00"],
                ["shipping", "refunded", "\u20ac4.95"],
                ["awaiting", "approval", "1"],
                [],
            ],
        )


class Others(ShopCase):
    def test_stock_list(self):
        self.paid_order(("MUG-7", 3))
        self.assertIn("MUG-7            17    20     3  Stoneware mug", stock.listing(self.conn, START.date()))

    def test_ledger_month(self):
        self.paid_order(("LAMP-3", 1))
        self.assertEqual(
            ledger.month_csv(self.conn, 2026, 11).splitlines(),
            ["month,account,currency,amount_minor", "2026-11,bank:paywick,EUR,8900", "2026-11,sales:goods,EUR,-8900"],
        )
