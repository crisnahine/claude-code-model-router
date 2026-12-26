import json
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

from lanebook import __version__
from tests.helpers import Clock, call, fine, make_app

REQUIRED, OPTIONAL = {"required": True, "timeout_ms": 5000}, {"required": False, "timeout_ms": 5000}


def limited():
    return "a text " + 20 * "that goes on "


def broken():
    raise ConnectionRefusedError("mail:hunter2@relay.fennick.example")


class Hanging:
    """A probe that hangs in its first call, until the test lets it go."""

    def __init__(self):
        self.calls, self.gate, self.gone = 0, threading.Event(), threading.Event()

    def __call__(self):
        self.calls += 1
        if self.calls == 1:
            self.gate.wait()
            self.gone.set()
            return "far too late"


class Health(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()

    def health(self, dependencies, **probes):
        self.app = make_app(self.clock, probes, dependencies)
        return self.again()

    def again(self):
        return call(self.app, "GET", "/health")

    def test_all_is_well(self):
        self.assertEqual(self.health({"database": REQUIRED, "lockers": {**OPTIONAL, "enabled": False}}, lockers=broken), (200, {
            "status": "ok", "version": __version__, "checked_at": "2026-12-07T05:00:00Z",
            "dependencies": {"database": {"status": "up", "required": True}, "lockers": {"status": "off", "required": False}}}))

    def test_what_a_probe_says(self):
        code, body = self.health({"database": REQUIRED, "mail": OPTIONAL}, database=limited, mail=broken)
        self.assertEqual((code, body["status"]), (200, "degraded"))
        self.assertEqual(body["dependencies"], {
            "database": {"status": "limited", "required": True, "note": limited()[:80]},
            "mail": {"status": "down", "required": False, "note": "ConnectionRefusedError"}})

    def test_a_required_one_is_down(self):
        code, body = self.health({"database": REQUIRED, "mail": OPTIONAL}, database=broken)
        self.assertEqual((code, body["status"]), (503, "down"))

    def test_hanging_probes_share_the_time(self):
        slow = {name: {"required": False, "timeout_ms": 300} for name in "abcdefgh"}
        gate = threading.Event()
        self.addCleanup(gate.set)
        began = time.monotonic()
        code, body = self.health({"database": REQUIRED, **slow}, **dict.fromkeys(slow, gate.wait))
        self.assertLess(time.monotonic() - began, 2)
        self.assertEqual((code, body["status"]), (200, "degraded"))
        self.assertEqual(body["dependencies"]["h"], {"status": "timeout", "required": False})
        self.assertEqual(body["dependencies"]["database"]["status"], "up")

    def test_kept_for_ten_seconds(self):
        calls = []
        first = self.health({"database": REQUIRED}, database=lambda: calls.append(1))
        self.clock.ahead(seconds=9)
        self.assertEqual(self.again(), first)
        self.assertEqual(len(calls), 1)
        self.clock.ahead(seconds=1)
        self.assertEqual(self.again()[1]["checked_at"], "2026-12-07T05:00:10Z")
        self.assertEqual(len(calls), 2)

    def test_called_again_only_when_it_is_back(self):
        probe = Hanging()
        self.assertEqual(self.health({"payments": {"required": True, "timeout_ms": 50}}, payments=probe)[0], 503)
        self.clock.ahead(seconds=10)
        self.assertEqual(self.again()[1]["dependencies"]["payments"], {"status": "timeout", "required": True})
        self.assertEqual(probe.calls, 1)
        probe.gate.set()
        probe.gone.wait(5)
        for _ in range(100):  # its thread needs a moment to end
            time.sleep(0.02)
            self.clock.ahead(seconds=10)
            code, body = self.again()
            if body["status"] != "down":
                break
        self.assertEqual((code, body["status"], probe.calls), (200, "ok", 2))

    def test_the_process_can_end(self):
        script = ("import json, sys, threading; sys.path.append(sys.argv[1])\n"
                  "from tests.helpers import call, make_app\n"
                  "app = make_app(None, {'mail': threading.Event().wait}, {'mail': {'required': False, 'timeout_ms': 50}})\n"
                  "print(json.dumps(call(app, 'GET', '/health')))")
        root = Path(__file__).resolve().parent.parent
        ended = subprocess.run([sys.executable, "-B", "-c", script, str(root)], capture_output=True, timeout=30)
        self.assertEqual(json.loads(ended.stdout)[1]["status"], "degraded")


if __name__ == "__main__":
    unittest.main()
