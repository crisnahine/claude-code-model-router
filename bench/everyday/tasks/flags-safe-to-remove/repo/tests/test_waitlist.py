import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "libs")]

from flagkit import flags  # noqa: E402

from services.booking.waitlist import Waiting, join, next_offers  # noqa: E402
from services.common.context import RequestContext  # noqa: E402

CTX = RequestContext(tenant="vantry", region="north", visitor="v1")


def party(ref, places, metres=0.0):
    return Waiting(ref, f"{ref}@mail.example", places, metres, dt.datetime(2026, 11, 2, 9, 0))


class WaitingList(unittest.TestCase):
    def setUp(self):
        flags.set_for_test("booking.waitlist-v2", True)
        flags.set_for_test("booking.waitlist-autofill", True)

    def test_a_party_joins_once(self):
        queue = []
        self.assertEqual(join(CTX, "S1", party("A", 2), queue)["position"], 1)
        self.assertEqual(join(CTX, "S1", party("A", 2), queue)["position"], 1)

    def test_a_small_party_passes_a_large_one(self):
        queue = [party("A", 6), party("B", 2), party("C", 1)]
        self.assertEqual([p.booking_ref for p in next_offers(CTX, queue, 3, 10.0)], ["B", "C"])

    def test_only_the_head_is_asked_without_autofill(self):
        flags.set_for_test("booking.waitlist-autofill", False)
        self.assertEqual(next_offers(CTX, [party("A", 6), party("B", 2)], 3, 10.0), [])


if __name__ == "__main__":
    unittest.main()
