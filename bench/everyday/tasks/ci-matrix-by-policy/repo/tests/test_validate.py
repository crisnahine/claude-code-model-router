import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import validate  # noqa: E402

TEAMS = {"teams": {"lamps": {"formerly": "lights"}, "doors": {}}, "groups": {"night-watch": {}}}
STEPS = [{"name": "Test", "run": "make test"}]
CI = {
    "service": "porch", "policy": "2026-11", "matrix": {"go": ["1.98", "1.99"]},
    "triggers": {"pull_request": True, "push": ["main"], "paths": ["**"], "nightly": None}, "env": {},
    "jobs": {"unit": {"runner": "ubuntu-24.04", "timeout_minutes": 3, "matrix": True, "steps": STEPS},
             "build": {"runner": "ubuntu-24.04", "needs": ["unit"], "runtime": "1.99", "steps": STEPS}},
    "required_checks": ["unit"], "cache": [], "notify": "#lamps",
}
DEPLOY = {
    "service": "porch", "policy": "2026-11", "runtime": "1.99", "image": "registry.example/porch",
    "environments": {
        "staging": {"url": "https://a.example", "replicas": 1, "deployers": ["team:lamps"], "auto": True},
        "production": {"url": "https://b.example", "replicas": 1, "deployers": ["oncall:lamps", "group:night-watch"],
                       "auto": False, "approvals": 1, "window": {"days": ["sun"], "from": "10:00", "to": "11:00"}}},
    "rollout": {"strategy": "rolling", "timeout_minutes": 5, "health": "/"}, "env": {}, "secrets": [],
}


class Form(unittest.TestCase):
    def ci(self, change):
        data = copy.deepcopy(CI)
        change(data)
        return list(validate.ci_faults(data, "porch", "go"))

    def deploy(self, change):
        data = copy.deepcopy(DEPLOY)
        change(data)
        return list(validate.deploy_faults(data, "porch", TEAMS))

    def test_a_right_pair(self):
        self.assertEqual(self.ci(lambda data: None) + self.deploy(lambda data: None), [])

    def test_a_job_that_is_needed_or_required_must_exist(self):
        faults = self.ci(lambda data: data["jobs"].pop("unit"))
        self.assertEqual(faults, ["job build: needs unit, which isn't a job", "required check unit isn't a job"])

    def test_versions_are_in_quotes(self):
        self.assertTrue(self.ci(lambda data: data["matrix"].update(go=[1.98])))
        self.assertTrue(self.ci(lambda data: data["jobs"]["build"].update(runtime=1.99)))
        self.assertTrue(self.deploy(lambda data: data.update(runtime=2)))

    def test_jobs_in_a_circle(self):
        faults = self.ci(lambda data: data["jobs"]["unit"].update(needs=["build"]))
        self.assertEqual(faults, ["job build waits for itself"])

    def test_a_time_limit_is_a_whole_number(self):
        for wrong in (0, "15", 2.5, True):
            with self.subTest(wrong=wrong):
                self.assertTrue(self.ci(lambda data: data["jobs"]["unit"].update(timeout_minutes=wrong)))

    def test_who_can_be_named(self):
        for text, count in (("team:lights", 0), ("oncall:doors", 0), ("user:ada", 0), ("group:lamps", 1), ("ada", 1)):
            with self.subTest(text=text):
                change = lambda data: data["environments"]["staging"].update(deployers=[text])  # noqa: E731
                self.assertEqual(len(self.deploy(change)), count)

    def test_a_window(self):
        for window in ({"days": ["sun"], "from": "11:00", "to": "10:00"}, {"days": ["Sunday"], "from": "1:00", "to": "2:00"}):
            with self.subTest(window=window):
                change = lambda data: data["environments"]["production"].update(window=window)  # noqa: E731
                self.assertEqual(len(self.deploy(change)), 1)


class Repository(unittest.TestCase):
    def test_all_files_have_the_right_form(self):
        self.assertEqual(validate.faults_of(ROOT), [])


if __name__ == "__main__":
    unittest.main()
