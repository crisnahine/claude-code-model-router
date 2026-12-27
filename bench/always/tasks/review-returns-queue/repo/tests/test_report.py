from boxoffice import report
from tests.support import HouseTest


class ReportTest(HouseTest):
    def test_the_sheet(self):
        self.call("POST", "/performances/1/basket", 2, seats=["B1", "B2"])
        self.call("POST", f"/orders/{self.order}/returns", 1, seats=["A6"])
        self.call("POST", "/performances/1/queue", 3, party=2)
        self.assertEqual(report.sheet(self.conn, 1).splitlines(), [
            "The Paper Lighthouse",
            "sold            5  £150.00",
            "in baskets      2",
            "on offer        0",
            "free           11",
            "in the queue    1",
        ])
