import unittest

from counter.picking import picking_list, read_bins


class Picking(unittest.TestCase):
    def test_the_walk(self):
        bins = {"A1": "C-12", "A2": "C-7", "A3": "A-30"}
        lines = [{"sku": s, "quantity": q} for s, q in (("A1", 1), ("A9", 5), ("A2", 2), ("A3", 3), ("A2", 4))]
        self.assertEqual([(b, s) for b, s, _ in picking_list(lines, bins)],
                         [("A-30", "A3"), ("C-7", "A2"), ("C-7", "A2"), ("C-12", "A1"), (None, "A9")])

    def test_the_bins_file(self):
        self.assertRegex(read_bins()["AB-101"], r"^[A-F]-\d+$")


if __name__ == "__main__":
    unittest.main()
