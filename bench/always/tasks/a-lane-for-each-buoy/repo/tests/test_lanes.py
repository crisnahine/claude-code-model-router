import threading
import unittest

from tideway.errors import Closed
from tideway.lanes import Lanes


class LanesTest(unittest.TestCase):
    def setUp(self):
        self.lock, self.handled = threading.Lock(), []

    def handle(self, buoy, message):
        with self.lock:
            self.handled.append((buoy, message))

    def test_the_messages_of_a_buoy_keep_their_order(self):
        lanes = Lanes(self.handle, workers=3)
        for number in range(60):
            lanes.put(f"KB{number % 4}", number)
        self.assertTrue(lanes.flush())
        for buoy in range(4):
            self.assertEqual([number for name, number in self.handled if name == f"KB{buoy}"], list(range(buoy, 60, 4)))
        self.assertEqual(lanes.close(), [])

    def test_handle_may_put(self):
        def handle(buoy, message):
            self.handle(buoy, message)
            if message:
                lanes.put(buoy, message - 1)

        lanes = Lanes(handle, workers=1, room=1)
        lanes.put("KB4", 5)
        lanes.close()
        self.assertEqual([message for _, message in self.handled], [5, 4, 3, 2, 1, 0])

    def test_a_message_that_fails(self):
        def handle(buoy, message):
            self.handle(buoy, message)
            if message == "bad":
                raise ValueError(message)

        lanes = Lanes(handle, pause=0.01, tries=3)
        lanes.put("KB4", "bad")
        lanes.put("KB4", "good")
        lanes.close()
        self.assertEqual([message for _, message in self.handled], ["bad", "bad", "bad", "good"])
        (buoy, message, error), = lanes.failed
        self.assertEqual((buoy, message, str(error)), ("KB4", "bad", "bad"))

    def test_closed_lanes_take_nothing(self):
        lanes = Lanes(self.handle)
        lanes.close()
        with self.assertRaises(Closed):
            lanes.put("KB4", "late")
        self.assertEqual(self.handled, [])
