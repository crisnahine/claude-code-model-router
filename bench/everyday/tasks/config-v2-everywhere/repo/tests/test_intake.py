import datetime as dt
import unittest
from pathlib import Path

from jobs import intake

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
MONDAY = dt.datetime(2026, 11, 2, 10, 0)


class IntakeTest(unittest.TestCase):
    def setUp(self):
        self.intake = intake.load("development", environ={})

    def test_a_shop_s_manifest(self):
        result = self.intake.check((SAMPLES / "manifest-garden-tools.csv").read_text(encoding="utf-8"), MONDAY)
        self.assertGreater(len(result["accepted"]), 90)
        self.assertLessEqual({reason for _, reason in result["rejected"]}, {"too heavy", "unknown carrier", "repeated"})

    def test_reasons(self):
        manifest = "A1, TNS, GB-SE, 3, standard\nA2, QQQ, GB-SE, 3, standard\nA3, TNS, GB-SE, 44, standard\nA4, TNS\n"
        self.assertEqual(self.intake.check(manifest, MONDAY), {
            "accepted": ["A1"],
            "rejected": [[2, "unknown carrier"], [3, "too heavy"], [4, "wrong number of columns"]],
            "collected_on": dt.date(2026, 11, 2)})

    def test_a_manifest_after_the_cutoff_waits_for_the_next_open_day(self):
        self.assertEqual(self.intake.collected_on(dt.datetime(2026, 11, 6, 18, 0)), dt.date(2026, 11, 9))

    def test_carriers(self):
        self.assertEqual(self.intake.carrier("VDF"), "Van Dorrel Freight")
        self.assertIsNone(self.intake.carrier("QQQ"))


if __name__ == "__main__":
    unittest.main()
