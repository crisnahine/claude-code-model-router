import threading
import unittest

from tideway.errors import Closed, Full
from tideway.lanes import Lanes

SOON = 10  # seconds in which something has to have happened on any machine


class Work:
    """A `handle` whose messages end when the test says so."""

    def __init__(self):
        self.news, self.begun, self.may_end = threading.Condition(), [], {}

    def __call__(self, buoy, message):
        with self.news:
            self.begun.append(message)
            self.news.notify_all()
            self.news.wait_for(lambda: self.may_end.get(message))
            how = self.may_end[message].pop(0)
        if how is not None:
            raise how

    def end(self, message, how=None):
        with self.news:
            self.may_end.setdefault(message, []).append(how)
            self.news.notify_all()

    def wait_for(self, *messages):
        with self.news:
            if not self.news.wait_for(lambda: len(self.begun) >= len(messages), SOON):
                raise AssertionError(f"only {self.begun} have begun")
            return self.begun == list(messages)


class Together(unittest.TestCase):
    def lanes(self, **settings):
        self.work = Work()
        self.made = Lanes(self.work, **settings)
        return self.made

    def aside(self, function, *args, **more):
        """Calls it in a thread of its own. The list that comes back gets the result or the error."""
        found = []

        def run():
            try:
                found.append(function(*args, **more))
            except (Full, Closed) as error:
                found.append(type(error))

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        found_in = lambda: (thread.join(SOON), found)[1]  # noqa: E731
        return found_in

    def test_buoys_take_turns(self):
        lanes = self.lanes(workers=1)
        for message in ("a1", "a2", "b1", "c1", "b2"):
            lanes.put(message[0], message)
        for message in ("a1", "b1", "c1", "a2", "b2"):
            self.work.end(message)
        self.assertTrue(lanes.flush(SOON))
        self.assertEqual(self.work.begun, ["a1", "b1", "c1", "a2", "b2"])
        lanes.close()

    def test_room(self):
        lanes = self.lanes(workers=1, room=1)
        lanes.put("a", "a1")
        self.work.wait_for("a1")
        lanes.put("a", "a2")
        with self.assertRaises(Full):
            lanes.put("b", "b1", timeout=0)
        with self.assertRaises(Full):
            lanes.put("b", "b2", timeout=0.02)
        late = self.aside(lanes.put, "c", "c1")
        self.work.end("a1")
        self.assertEqual(late(), [None])
        for message in ("a2", "c1"):
            self.work.end(message)
        self.assertEqual(lanes.close(), [])
        self.assertEqual(self.work.begun, ["a1", "a2", "c1"])

    def test_the_worker_is_free_during_a_pause(self):
        lanes = self.lanes(workers=1, pause=1000)
        for message in ("a1", "a2", "b1"):
            lanes.put(message[0], message)
        self.work.end("a1", ValueError())
        self.assertTrue(self.work.wait_for("a1", "b1"))
        self.assertEqual(lanes.waiting, 2)
        for message in ("b1", "a1", "a2"):
            self.work.end(message)
        lanes.close()
        self.assertEqual(self.work.begun, ["a1", "b1", "a1", "a2"])

    def test_flush_leaves_out_what_comes_later(self):
        lanes = self.lanes(workers=2)
        lanes.put("a", "a1")
        self.work.wait_for("a1")
        flush = self.aside(lanes.flush)
        self.assertFalse(lanes.flush(0.01))
        lanes.put("b", "b1")
        self.work.end("a1")
        self.assertEqual(flush(), [True])
        self.work.end("b1")
        lanes.close()

    def test_drop(self):
        lanes = self.lanes(workers=1, room=2)
        lanes.put("a", "a1")
        self.work.wait_for("a1")
        lanes.put("b", "b1")
        lanes.put("a", "a2")
        blocked, flush = self.aside(lanes.put, "c", "c1"), self.aside(lanes.flush)
        closing = self.aside(lanes.close, drop=True)
        self.assertEqual((blocked(), flush()), ([Closed], [False]))
        self.work.end("a1", ValueError())
        self.assertEqual(closing(), [[("a", "a1"), ("b", "b1"), ("a", "a2")]])

    def test_handle_cannot_wait_for_itself(self):
        errors = []

        def handle(buoy, message):
            for call in (lanes.flush, lanes.close):
                try:
                    call()
                except RuntimeError as error:
                    errors.append(error)

        lanes = Lanes(handle)
        lanes.put("a", "a1")
        lanes.close()
        self.assertEqual(len(errors), 2)
