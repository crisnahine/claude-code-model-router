import contextlib
import io
import json
import unittest
from pathlib import Path

from packroom.cli import main

SAMPLE = str(Path(__file__).resolve().parent.parent / "samples" / "orders-2026-11.json")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Commands(unittest.TestCase):
    def test_offers(self):
        code, out, _ = run("offers", SAMPLE)
        self.assertEqual(code, 0)
        self.assertIn("H-48102     quickmere        6.80\n", out)
        self.assertIn("H-48106     halvorden       37.26\n", out)
        self.assertIn("H-48113     nobody takes it (", out)

    def test_quote_with_a_refusal(self):
        _, out, _ = run("quote", "ostrevin", SAMPLE)
        rows = {row["order"]: row for row in map(json.loads, out.splitlines())}
        self.assertEqual(rows["H-48122"]["lines"], {"freight": "15.40", "fuel": "1.89", "signature": "1.80", "insurance": "5.07"})
        self.assertEqual(rows["H-48121"]["refused"], "contents")

    def test_manifest(self):
        _, out, _ = run("manifest", "halvorden", SAMPLE, "--day", "2026-11-19")
        self.assertIn("Halvorden Freight, account HF-20938, 2026-11-19", out)
        self.assertIn("3 shipments, 5 parcels, 13.5 kg, EUR 140.82", out)

    def test_errors_go_to_stderr(self):
        for argv in (("track", "123"), ("pickup", "pigeon", "2026-11-19T09:00")):
            code, out, err = run(*argv)
            self.assertEqual((code, out), (1, ""))
            self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
