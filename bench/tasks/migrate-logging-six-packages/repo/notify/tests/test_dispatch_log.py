"""Tests for notify.dispatch with a recording logger."""
import unittest

from notify import dispatch
from notify.testing import RecordingLog

MESSAGES = [
    {"message_id": "MSG-0001", "channel": "email", "attempts": 0},
    {"message_id": "MSG-0002", "channel": "fax", "attempts": 0},
    {"message_id": "MSG-0003", "channel": "sms", "attempts": 3},
    {"message_id": "MSG-0004", "channel": "push", "attempts": 1},
]


class DispatchTest(unittest.TestCase):
    def test_failures_are_logged_and_counted(self):
        log = RecordingLog()
        result = dispatch.Dispatcher(log=log).deliver(MESSAGES)
        self.assertEqual(result, {"sent": ["MSG-0001", "MSG-0004"], "failed": ["MSG-0002", "MSG-0003"]})
        self.assertEqual(log.count(), 5)
        self.assertEqual(log.severe(), 2)
        self.assertTrue(log.mentions("MSG-0003"))
        self.assertFalse(log.mentions("MSG-0009"))

    def test_a_clean_run_logs_nothing_severe(self):
        log = RecordingLog()
        result = dispatch.Dispatcher(log=log, limit=5).deliver([MESSAGES[0], MESSAGES[2]])
        self.assertEqual(result, {"sent": ["MSG-0001", "MSG-0003"], "failed": []})
        self.assertEqual((log.count(), log.severe()), (3, 0))
        self.assertTrue(log.mentions("MSG-0001"))

    def test_the_module_function_uses_the_module_logger(self):
        self.assertEqual(dispatch.deliver(MESSAGES, limit=4),
                         {"sent": ["MSG-0001", "MSG-0003", "MSG-0004"], "failed": ["MSG-0002"]})


if __name__ == "__main__":
    unittest.main()
