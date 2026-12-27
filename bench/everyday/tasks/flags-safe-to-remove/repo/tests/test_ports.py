import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "libs")]

from flagkit import flags  # noqa: E402

from services.common.context import RequestContext  # noqa: E402
from services.search.ports import Port, find, nearby  # noqa: E402

CTX = RequestContext(tenant="corran", region="isles", visitor="v1")
PORTS = {
    "HVN": Port("HVN", "Hook Haven", 51.98, 4.12),
    "ALD": Port("ALD", "Aldermouth", 54.61, -5.90),
    "CRN": Port("CRN", "Corran North", 56.72, -5.24),
    "CRS": Port("CRS", "Corran South", 56.69, -5.23),
}


class Ports(unittest.TestCase):
    def setUp(self):
        for key in ("search.port-synonyms", "search.nearby-ports"):
            flags.set_for_test(key, True)
        flags.set_for_test("search.fuzzy-ports", False)

    def test_a_synonym(self):
        self.assertEqual([p.code for p in find(CTX, "The  Hook", PORTS)], ["HVN"])

    def test_the_start_of_a_word(self):
        self.assertEqual([p.code for p in find(CTX, "corr", PORTS)], ["CRN", "CRS"])

    def test_no_guess_at_a_wrong_spelling(self):
        self.assertEqual(find(CTX, "Aldermuth", PORTS), [])

    def test_nearby(self):
        self.assertEqual([p.code for p in nearby(CTX, PORTS["CRN"], PORTS)], ["CRS"])


if __name__ == "__main__":
    unittest.main()
