import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import plan  # noqa: E402

JOBS = {
    "sand": {"runner": "ubuntu-24.04", "timeout_minutes": 4},
    "paint": {"runner": "ubuntu-24.04", "timeout_minutes": 7, "needs": ["sand"], "matrix": True},
    "sweep": {"runner": "ubuntu-24.04-large", "timeout_minutes": 9, "runtime": "7"},
}


class Order(unittest.TestCase):
    def test_a_job_waits_for_what_it_needs(self):
        self.assertEqual(plan.stages(JOBS), [["sand", "sweep"], ["paint"]])

    def test_a_circle(self):
        with self.assertRaisesRegex(ValueError, "a, b"):
            plan.stages({"a": {"needs": ["b"]}, "b": {"needs": ["a"]}})

    def test_the_longest_way(self):
        self.assertEqual(plan.longest(JOBS), 11)

    def test_a_job_without_a_limit(self):
        self.assertEqual(plan.longest({"a": {}}), plan.NO_LIMIT)

    def test_lines(self):
        ci = {"service": "fence", "matrix": {"go": ["5", "6"]}, "jobs": JOBS, "required_checks": ["paint"]}
        text = list(plan.lines(ci))
        self.assertEqual(text[0], "fence: go, at most 11 minutes")
        self.assertRegex(text[3], r"2 +paint +7 m +ubuntu-24.04 +5, 6 +required$")


if __name__ == "__main__":
    unittest.main()
