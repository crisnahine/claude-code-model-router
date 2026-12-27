import io
import json
import tempfile
import threading
import unittest
from pathlib import Path

from tideway import messages
from tideway.cli import main
from tideway.errors import MessageError, ServiceError
from tideway.station import Station

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class Service:
    """Keeps what it's sent, and refuses the messages in `bad`."""

    def __init__(self, *bad):
        self._lock, self._bad = threading.Lock(), bad
        self.sent = []

    def send(self, body):
        if body.get("number") in self._bad:
            raise ServiceError("the service answered with 500")
        with self._lock:
            self.sent.append(body)

    def of(self, buoy):
        return [body.get("number", body.get("again")) for body in self.sent if body["buoy"] == buoy]


class Messages(unittest.TestCase):
    def test_a_message(self):
        self.assertEqual(messages.parse("KB4 314 wave=2.6 gust=19.0 lost=312-313"), ("KB4", 314, {"wave": 2.6, "gust": 19.0}, (312, 313)))

    def test_what_is_no_message(self):
        for line in ("KB4", "KB4 x wave=2", "kb4 1 wave=2", "KB4 1 wave=two", "KB4 1 rain=2", "KB4 1 wave=1 wave=2"):
            with self.assertRaises(MessageError):
                messages.parse(line)


class StationTest(unittest.TestCase):
    def test_it_asks_for_lost_messages(self):
        service = Service()
        station = Station(service)
        for line in (EXAMPLES / "dish-1.txt").read_text().splitlines():
            station.hear(line)
        self.assertEqual(station.stop(), 0)
        self.assertEqual([number for number in service.of("KB4") if isinstance(number, int)], [311, 314, 315, 316])
        self.assertIn([312, 313], service.of("KB4"))
        self.assertEqual(service.of("SR2"), [1480, 1481])
        self.assertEqual(station.report(), {"heard": 8, "unreadable": 1, "waiting": 0, "failed": 0})

    def test_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "config.json"
            config.write_text(json.dumps({"url": "https://service.example", "key": "k", "lanes": {"pause": 0.01, "tries": 2}}))
            out, service = io.StringIO(), Service(1481)
            self.assertEqual(main(["replay", str(config), str(EXAMPLES / "dish-1.txt")], service, out), 1)
        self.assertEqual(service.of("SR2"), [1480])
        self.assertEqual(out.getvalue().split(), ["heard", "8", "unreadable", "1", "waiting", "0", "failed", "1"])
