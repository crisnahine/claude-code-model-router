import tempfile
import unittest

from skerry import access, config, metrics
from skerry.server import Proxy

MINUTE = 60_000


class Gate(unittest.TestCase):
    def gate(self, text="", tokens=None):
        return access.Gate(config.load("[access]\nallow = 10.0.0.0/8\ndeny = 10.9.0.0/16\n" + text)[0], tokens)

    def test_networks(self):
        gate = self.gate()
        self.assertEqual(gate.decide("10.1.1.1", None, 0), ("ok", None))
        self.assertEqual(gate.decide("10.9.1.1", None, 0), ("refused", "address"))
        self.assertEqual(gate.decide("192.0.2.1", None, 0), ("refused", "address"))
        self.assertEqual(gate.decide("2001:db8::1", None, 0), ("refused", "address"))

    def test_tokens(self):
        gate = self.gate("anonymous_read = no\n", {"s3cret": "build"})
        self.assertEqual(gate.decide("10.1.1.1", "s3cret", 0), ("ok", "build"))
        self.assertEqual(gate.decide("10.1.1.1", None, 0), ("refused", "token needed"))

    def test_shut_out_for_a_while(self):
        gate = self.gate("max_failures = 2\n", {"s3cret": "build"})
        for _ in range(2):
            self.assertEqual(gate.decide("10.1.1.1", "guess", 0), ("refused", "unknown token"))
        self.assertEqual(gate.decide("10.1.1.1", "s3cret", MINUTE), ("refused", "too many failures"))
        self.assertEqual(gate.decide("10.1.1.1", "s3cret", 15 * MINUTE), ("ok", "build"))


class Requests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        settings, _ = config.load(f"[cache]\npath = {folder.name}\nttl = 10m\n")
        self.asked = []
        self.proxy = Proxy(settings, [("/pypi/", "https://a.example/")], fetcher=self.fetcher)

    def fetcher(self, settings, url):
        self.asked.append(url)
        return 200, b"wheel"

    def test_the_second_time_is_a_hit(self):
        for now in (0, MINUTE):
            self.assertEqual(self.proxy.handle("/pypi/a", "127.0.0.1", now=now), (200, b"wheel"))
        self.assertEqual(self.asked, ["https://a.example/a"])
        self.assertIn('skerry_requests_total{outcome="hit"} 1', self.proxy.counters.page())

    def test_offline(self):
        new = dict(self.proxy.settings, **{"cache.offline": True, "server.port": 9000})
        self.assertEqual(self.proxy.apply(new), ["server.port"])
        self.assertEqual(self.proxy.handle("/pypi/a", "127.0.0.1", now=0)[0], 504)
        self.assertEqual(self.asked, [])

    def test_links(self):
        self.assertEqual(self.proxy.link("/pypi/a", "box:8480"), "http://box:8480/pypi/a")
        self.proxy.settings["server.base_url"] = "https://packages.example/"
        self.assertEqual(self.proxy.link("/pypi/a", "box:8480"), "https://packages.example/pypi/a")

    def test_the_front_page(self):
        page = self.proxy.handle("/", "127.0.0.1", now=0, host="box:8480")
        self.assertEqual(page, (200, b"http://box:8480/pypi/\n"))
        self.proxy.settings["server.base_url"] = "https://packages.example"
        page = self.proxy.handle("/", "127.0.0.1", now=0, host="box:8480")
        self.assertEqual(page, (200, b"https://packages.example/pypi/\n"))
        self.assertEqual(self.asked, [])


class Page(unittest.TestCase):
    def test_an_unknown_counter(self):
        with self.assertRaises(KeyError):
            metrics.Counters().add("reqests")


if __name__ == "__main__":
    unittest.main()
