import unittest

from skerry import config, reload


class Plan(unittest.TestCase):
    def test_a_live_option_is_taken_over(self):
        old, _ = config.load("")
        new, _ = config.load("[log]\nlevel = debug\n")
        running, waiting = reload.plan(old, new)
        self.assertEqual((running["log.level"], waiting), ("debug", []))

    def test_a_fixed_option_waits(self):
        old, _ = config.load("")
        new, _ = config.load("[server]\nport = 9000\n[log]\nlevel = error\n")
        running, waiting = reload.plan(old, new)
        self.assertEqual(waiting, ["server.port"])
        self.assertEqual(running["server.port"], old["server.port"])
        self.assertEqual(running["log.level"], "error")


if __name__ == "__main__":
    unittest.main()
