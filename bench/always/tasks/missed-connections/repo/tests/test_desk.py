import unittest

from hub import desk, journal, rooms, times
from hub.errors import Refused
from tests.support import NOW, box, hub


class Times(unittest.TestCase):
    def test_ready(self):
        state = hub()
        for more, want in (({}, "14:30"), ({"cooled": True}, "14:00"), ({"dangerous": "3"}, "15:30"), ({"cooled": True, "dangerous": "3"}, "15:30")):
            self.assertEqual(times.write(times.ready(state, box(**more))), f"2026-11-03T{want}")

    def test_only_full_times(self):
        for text in ("14:50", "2026-11-3T14:50", "2026-11-03 14:50", "2026-11-31T10:00", ""):
            with self.assertRaises(Refused):
                times.parse(text)

    def test_spoken(self):
        self.assertEqual(times.spoken("2026-11-04T06:10"), "4 Nov at 06:10")


class Rooms(unittest.TestCase):
    def test_left(self):
        state = hub(X1=box("D1", feet=45, kilos=30000, cooled=True), X2=box("D1", feet=20), X3=box("D2"))
        self.assertEqual(rooms.left(state, "D1"), (5, 45000, 1))

    def test_clash(self):
        self.assertTrue(rooms.clash(box(dangerous="5"), box(dangerous="3")))
        self.assertFalse(rooms.clash(box(dangerous="3"), box(dangerous="3")))
        self.assertFalse(rooms.clash(box(dangerous="1"), box()))


class Book(unittest.TestCase):
    def refused(self, state, number, train, why):
        with self.assertRaisesRegex(Refused, why):
            desk.book(state, number, train, NOW)

    def test_a_box_that_is_ready_as_the_train_closes(self):
        state = hub(X1=box())
        self.assertEqual(desk.book(state, "X1", "D1", NOW), ["X1"])
        self.assertEqual((state["boxes"]["X1"]["train"], state["boxes"]["X1"]["status"]), ("D1", "booked"))
        self.assertEqual(state["journal"], [{"at": NOW, "what": "booked", "box": "X1", "to": "D1"}])

    def test_refusals(self):
        state = hub(X1=box(dangerous="3"), X2=box("D2", feet=45), X3=box("D2", feet=45), X4=box(feet=30), X5=box("D1", dangerous="5"),
                    X6=box(arrival="A2", dangerous="3"))
        self.refused(state, "X1", "D1", "closes before")
        self.refused(state, "X1", "D3", "goes to Tirrel")
        self.refused(state, "X4", "D2", "no room")
        self.refused(state, "X2", "D1", "X2 is booked")
        self.refused(state, "X6", "D1", "dangerous goods")

    def test_a_group_goes_as_a_whole(self):
        state = hub(X1=box(group="G1"), X2=box(group="G1", arrival="A2"), X3=box())
        self.assertEqual(desk.book(state, "X2", "D2", NOW), ["X1", "X2"])
        self.assertIsNone(state["boxes"]["X3"]["train"])


class Leaving(unittest.TestCase):
    def test_gone(self):
        state = hub(X1=box("D1"), X2=box("D2"))
        desk.gone(state, "D1", NOW)
        self.assertEqual([state["boxes"][each]["status"] for each in ("X1", "X2")], ["gone", "booked"])
        with self.assertRaisesRegex(Refused, "D1 is gone"):
            desk.gone(state, "D1", NOW)

    def test_in(self):
        state = hub()
        desk.arrived(state, "A1", "2026-11-03T12:58", "2026-11-03T13:00")
        self.assertEqual(state["arrivals"]["A1"]["status"], "in")
        with self.assertRaisesRegex(Refused, "in already"):
            desk.arrived(state, "A2", "2026-11-03T12:58", NOW)


class Notices(unittest.TestCase):
    def test_not_everybody_wants_them(self):
        state = hub()
        for code in ("C1", "C2"):
            journal.tell(state, NOW, code, "Hello", ["A line."])
        self.assertEqual(state["notices"], [{"at": NOW, "customer": "C1", "subject": "Hello", "lines": ["A line."]}])


if __name__ == "__main__":
    unittest.main()
