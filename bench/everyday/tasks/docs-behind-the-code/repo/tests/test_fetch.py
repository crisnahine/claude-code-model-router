import unittest

from skerry import config, fetch, upstreams


class Tries(unittest.TestCase):
    def setUp(self):
        self.settings, _ = config.load("[fetch]\nretries = 2\nbackoff = 200ms\n")
        self.slept = []

    def fetch(self, *answers):
        left = list(answers)
        return fetch.fetch(self.settings, "https://a.example/x", lambda *_: left.pop(0), self.slept.append)

    def test_an_answer_ends_it(self):
        self.assertEqual(self.fetch((404, b"")), (404, b""))
        self.assertEqual(self.slept, [])

    def test_tries_again(self):
        self.assertEqual(self.fetch((503, b""), (200, b"ok")), (200, b"ok"))
        self.assertEqual(len(self.slept), 1)

    def test_gives_up(self):
        with self.assertRaisesRegex(fetch.FetchError, "status 502"):
            self.fetch((502, b""), (502, b""), (502, b""))
        self.assertEqual(len(self.slept), 2)

    def test_pauses_double(self):
        self.assertEqual(list(fetch.waits(self.settings, chance=lambda: 0)), [200, 400])

    def test_only_web_addresses(self):
        with self.assertRaises(fetch.FetchError):
            fetch.fetch(self.settings, "file:///etc/passwd")


class Upstreams(unittest.TestCase):
    ROUTES = upstreams.parse("/pypi/ https://a.example/simple/  # the index\n\n/pypi/files/ https://b.example\n")

    def test_the_longest_prefix_wins(self):
        self.assertEqual(upstreams.address(self.ROUTES, "/pypi/files/x.whl"), "https://b.example/x.whl")
        self.assertEqual(upstreams.address(self.ROUTES, "/pypi/x/"), "https://a.example/simple/x/")

    def test_no_way_out_of_an_index(self):
        self.assertIsNone(upstreams.address(self.ROUTES, "/pypi/../secret"))
        self.assertIsNone(upstreams.address(self.ROUTES, "/npm/x"))

    def test_a_wrong_line_is_named(self):
        for text in ("/pypi/", "pypi/ https://a.example/", "/a/ ftp://a.example/", "/a/ https://x/\n/a/ https://y/"):
            with self.subTest(text=text), self.assertRaisesRegex(upstreams.UpstreamError, "line [12]"):
                upstreams.parse(text)


if __name__ == "__main__":
    unittest.main()
