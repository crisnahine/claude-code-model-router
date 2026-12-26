import io
import tempfile
import unittest
from pathlib import Path

from skerry import cli, config
from skerry.options import BY_NAME, OPTIONS

SHIPPED = Path(__file__).resolve().parent.parent / "packaging" / "skerry.ini"


class Load(unittest.TestCase):
    def faults(self, text):
        with self.assertRaises(config.ConfigError) as caught:
            config.load(text)
        return caught.exception.faults

    def test_an_empty_file_is_enough(self):
        settings, warnings = config.load("")
        self.assertEqual(set(settings), {option.name for option in OPTIONS})
        self.assertEqual(warnings, [])

    def test_the_shipped_file_has_no_faults(self):
        self.assertEqual(config.load_file(SHIPPED)[1], [])

    def test_what_the_file_says_counts(self):
        settings, _ = config.load("[server]\nport = 9000\n[log]\nformat = json\n")
        self.assertEqual((settings["server.port"], settings["log.format"]), (9000, "json"))

    def test_an_empty_value_is_as_good_as_none(self):
        settings, _ = config.load("[log]\nformat =\npath =\n")
        self.assertIsNone(settings["log.path"])
        self.assertIsNotNone(settings["log.format"])

    def test_every_fault_is_told_at_once(self):
        faults = self.faults("[cache]\npath = /x\nttl = soon\ncolour = red\n[fetch]\nverify_tls = perhaps\n")
        self.assertEqual([fault.split(":")[0] for fault in faults], ["cache.ttl", "cache.colour", "fetch.verify_tls"])

    def test_both_ends_are_allowed(self):
        option = BY_NAME["log.keep"]
        for value, count in ((option.low, 0), (option.high, 0), (option.low - 1, 1), (option.high + 1, 1)):
            self.assertEqual(len(list(config.bounds({"log.keep": value}))), count, value)

    def test_metrics_go_where_the_proxy_is(self):
        settings, _ = config.load("[server]\naddress = 10.1.2.3\n")
        self.assertEqual(settings["metrics.address"], "10.1.2.3")

    def test_options_that_do_not_go_together(self):
        self.assertIn("cache.max_object", self.faults("[cache]\nmax_size = 3GiB\nmax_object = 4GiB\n")[0])

    def test_a_file_that_is_no_config_file(self):
        self.assertEqual(len(self.faults("port = 9000\n")), 1)


class Check(unittest.TestCase):
    def run_check(self, text, *options):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "skerry.ini"
            path.write_text(text)
            return cli.main(["check", *options, str(path)], out), out.getvalue()

    def test_ok(self):
        self.assertEqual(self.run_check("[log]\nlevel = debug\n"), (0, "ok\n"))

    def test_a_warning_fails_only_when_strict(self):
        text = "[cache]\ndir = /srv/skerry\n"
        self.assertEqual(self.run_check(text)[0], 0)
        code, out = self.run_check(text, "--strict")
        self.assertEqual(code, 1)
        self.assertIn("warning: cache.dir is called cache.path", out)


if __name__ == "__main__":
    unittest.main()
