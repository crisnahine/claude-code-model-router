"""A small shop for the tests, in a folder of its own."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from orderdesk import cli

PRODUCTS = [
    {"sku": "HARB-1000", "name": "Harbour Espresso 1000 g", "group": "espresso", "grams": 1000,
     "prices": [{"from": "2026-01-01", "cents": 2400}, {"from": "2026-05-01", "cents": 2500}], "quantity_rates": [{"from": 12, "percent": 5}, {"from": 24, "percent": 9}]},
    {"sku": "FILT-250", "name": "Mill Lane Filter 250 g", "group": "filter", "grams": 250, "prices": [{"from": "2026-01-01", "cents": 890}], "quantity_rates": []},
    {"sku": "TAMP-58", "name": "Tamper 58 mm", "group": "machine-care", "grams": 0, "prices": [{"from": "2026-01-01", "cents": 2790}], "quantity_rates": []},
]
CUSTOMERS = [
    {"code": "C-001", "name": "Café Lantern", "town": "Brackwell", "zone": "town", "standing_rates": []},
    {"code": "C-002", "name": "Hollow Oak Inn", "town": "Netherby", "zone": "valley", "standing_rates": [{"from": "2026-01-01", "percent": 7}, {"from": "2026-07-01", "percent": 10}]},
    {"code": "C-003", "name": "Pier Kiosk", "town": "Skelling", "zone": "islands", "standing_rates": []},
]
OFFERS = [{"name": "Filter weeks", "for": "filter", "from": "2026-10-12", "to": "2026-10-31", "percent": 8}]
COUPONS = [{"code": "WELCOME", "least": 4000, "cents": 1000}, {"code": "AUTUMN26", "least": 10000, "percent": 5}]


class WithShop(unittest.TestCase):
    """Each test gets a fresh data folder without orders. The first order is 20001."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for name, rows in (("products", PRODUCTS), ("customers", CUSTOMERS), ("offers", OFFERS), ("coupons", COUPONS), ("orders", [])):
            (self.folder / f"{name}.json").write_text(json.dumps(rows), encoding="utf-8")

    def desk(self, command, on=None):
        """(exit code, stdout, stderr) of a command, given as the desk types it."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main([*command.split(), *(["--on", on] if on else []), "--data", str(self.folder)])
        return code, out.getvalue(), err.getvalue().strip()

    def do(self, command, on):
        code, _, error = self.desk(command, on)
        self.assertEqual((code, error), (0, ""))

    def order(self, number=20001):
        return json.loads(self.desk(f"show {number} --json")[1])

    def lines(self, number=20001):
        return [(line["sku"], line["quantity"], line["unit"], line["rate"]) for line in self.order(number)["lines"]]

    def stored(self):
        return json.loads((self.folder / "orders.json").read_text(encoding="utf-8"))
