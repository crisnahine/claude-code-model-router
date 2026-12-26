import contextlib
import io
import json

from daybook import text
from daybook.cli import main

from .helpers import DataCase


class Commands(DataCase):
    def run_command(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([*argv, "--data", str(self.data)])
        return code, out.getvalue(), err.getvalue()

    def test_table_for_people(self):
        self.web("2026-05-04", "W-1,phoenix,2026-05-04T19:05:09Z,sale,123456")
        code, out, _ = self.run_command("daily", "phoenix", "2026-05-04")
        self.assertEqual(code, 0)
        self.assertIn("04 May 12:05:09  W-1    web     sale  1,234.56", out)
        self.assertIn("Gross 1,234.56 USD", out)

    def test_json(self):
        code, out, _ = self.run_command("week", "phoenix", "2026-05-04", "--json")
        self.assertEqual((code, len(json.loads(out)["days"])), (0, 7))

    def test_export_is_csv(self):
        self.web("2026-05-04", "W-1,phoenix,2026-05-04T19:05:09Z,sale,1086")
        _, out, _ = self.run_command("export", "phoenix", "2026-05-04", "2026-05-04")
        self.assertEqual(out, "date,order,source,placed_at,kind,total,vat\n2026-05-04,W-1,web,2026-05-04T19:05:09Z,sale,1086,86\n")

    def test_errors(self):
        for argv in (["daily", "nowhere", "2026-05-04"], ["daily", "phoenix", "4 May"], ["due", "--at", "now"]):
            with self.subTest(argv):
                code, out, err = self.run_command(*argv)
                self.assertEqual((code, out, err.count("\n")), (2, "", 1))

    def test_check(self):
        self.assertEqual(self.run_command("check")[1], "All fits.\n")
        self.web("2026-05-04", "W-1,phoenix,2026-05-05T19:05:09Z,sale,1086", "W-2,tucson,2026-05-04T19:05:09Z,sale,1086")
        self.till("phoenix", "2026-05-04", "12:41:07 T1-2 sale 1490", "12:43:07 T1-2 sale 1490")
        self.till("leipzig", "2026-05-04", "12:41 T1-2 sale 1490")
        found = json.loads(self.run_command("check", "--json")[1])
        self.assertEqual([f.split(": ", 1)[1] for f in found], [
            "an order of 2026-05-05", "no such branch: tucson", "not a till line", "T1-2 is there twice"])


class Text(DataCase):
    def test_money(self):
        self.assertEqual([text.money(c) for c in (0, 5, 123456789, -1050)], ["0.00", "0.05", "1,234,567.89", "-10.50"])
