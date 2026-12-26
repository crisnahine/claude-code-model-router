import unittest

from tests.helpers import Clock, service

PEOPLE, FOLDERS = ("ann", "ben", "cleo", "gil"), ("top", "plans", "tools", "safe")


def reads(gate, *questions):
    before = gate.directory.reads
    for person, folder in questions:
        gate.role(person, folder)
        gate.may(person, "read", folder)
    return gate.directory.reads - before


class Reads(unittest.TestCase):
    def test_second_time_is_free(self):
        gate = service()
        every = [(p, f) for p in PEOPLE for f in FOLDERS]
        self.assertGreater(reads(gate, *every), 0)
        self.assertEqual(reads(gate, *every), 0)

    def test_after_an_hour_we_look_again(self):
        clock = Clock()
        gate = service(clock)
        reads(gate, ("ann", "top"))
        clock.now += 3599
        self.assertEqual(reads(gate, ("ann", "top")), 0)
        clock.now += 1
        self.assertGreater(reads(gate, ("ann", "top")), 0)

    def test_others_do_not_pay_for_a_change(self):
        gate = service()
        others = [("ann", f) for f in FOLDERS]
        reads(gate, *others)
        gate.leave("cleo", "night")
        gate.join("cleo", "night")
        gate.suspend("gil")
        self.assertEqual(reads(gate, *others), 0)


if __name__ == "__main__":
    unittest.main()
