"""A small installation in a temporary folder, for the tests."""
import datetime
import shutil
import tempfile
import unittest
from pathlib import Path

from stockroom import app as application
from stockroom.models import Item, OrderLine
from stockroom.settings import Settings

ITEMS = (
    Item("TENT-DUO", "Tent Duo", "item", "Karrowby Tents", 5, 2900),
    Item("MAT-FOAM", "Foam mat", "item", "Loamfield Textiles", 20, 410),
    Item("STOVE-1", "Stove, one burner", "item", "Brenn & Voss", 10, 480),
    Item("ROPE-60", "Rope, 60 m", "item", "Steilwerk Climbing", 4, 3700),
    Item("KIT-WEEKEND", "Weekend kit", "kit", "Fennimore", 0, 4200),
)


class FakeClock:
    def __init__(self):
        self.time = 1000.0

    def now(self):
        return datetime.datetime(2026, 11, 2, 9, 0, tzinfo=datetime.timezone.utc)

    def ticks(self):
        return self.time


def lines(**quantities):
    """lines(TENT_DUO=1) is one line for one TENT-DUO."""
    return [OrderLine(sku.replace("_", "-"), quantity) for sku, quantity in quantities.items()]


class StockTest(unittest.TestCase):
    cache_enabled = True

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.clock = FakeClock()
        settings = Settings(database=str(self.folder / "stock.db"), cache_enabled=self.cache_enabled)
        self.app = application.build(settings, self.clock)
        with self.app.repository.transaction() as tx:
            for item in ITEMS:
                tx.save_item(item)
        self.service = self.app.service
        self.levels = self.app.levels
        self.service.define_kit("KIT-WEEKEND", {"TENT-DUO": 1, "MAT-FOAM": 2, "STOVE-1": 1})
        for sku, warehouse, count in (("TENT-DUO", "HAL", 8), ("TENT-DUO", "NOR", 3), ("MAT-FOAM", "HAL", 40),
                                      ("MAT-FOAM", "NOR", 9), ("STOVE-1", "HAL", 12), ("STOVE-1", "NOR", 6),
                                      ("ROPE-60", "HAL-2", 7)):
            self.service.receive(sku, warehouse, count, "test")

    def available(self, sku, warehouse, channel="web"):
        return self.levels.get_level(sku, warehouse, channel).available
