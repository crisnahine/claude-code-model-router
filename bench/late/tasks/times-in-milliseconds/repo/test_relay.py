"""How version 5 behaves at a few places. Times and durations are whole milliseconds."""
import shutil
import tempfile
import unittest
from pathlib import Path

from relay import clock, config, frames, journal, report, store
from relay.cache import Cache

DATA = Path(__file__).resolve().parent / "data"
START = 1793606400  # seconds, as clock.source gives them


class RelayTest(unittest.TestCase):
    def setUp(self):
        self.time = START
        self.addCleanup(setattr, clock, "source", clock.source)
        clock.source = lambda: self.time

    def test_the_clock_gives_milliseconds(self):
        self.time = START + 0.25
        self.assertEqual(clock.now(), START * 1000 + 250)

    def test_settings(self):
        settings = config.load(DATA / "relay.json")
        self.assertEqual((settings.timeout, settings.retry_first), (7500, 250))

    def test_the_cache_forgets_after_five_minutes(self):
        cache = Cache()
        cache.put("a", 1)
        self.time += 299
        self.assertEqual(cache.get("a"), 1)
        self.time += 2
        self.assertIsNone(cache.get("a"))

    def test_an_old_journal_goes_on(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(shutil.copy(DATA / "journal.log", folder))
            journal.write(path, "start")
            self.assertEqual([line["at"] for line in journal.read(path)][:2], [1793606400000, 1793606400250])

    def test_an_old_database_goes_on(self):
        with tempfile.TemporaryDirectory() as folder:
            parcels = store.Store(shutil.copy(DATA / "relay.db", folder))
            self.assertEqual(parcels.get("OLD-1")["due"], 1793700000000)
            parcels.db.close()

    def test_a_printer_gets_the_frame_it_knows(self):
        self.assertEqual(frames.pack(1, START * 1000).hex(), "016ae843000078")

    def test_a_line_for_people(self):
        parcel = {"id": "P", "seen": (START - 7500) * 1000, "due": None}
        self.assertEqual(report.line(parcel), "P seen 02 Nov 05:55, 2 h 5 min ago")


if __name__ == "__main__":
    unittest.main()
