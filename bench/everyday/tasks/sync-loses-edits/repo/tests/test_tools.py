import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from bookbridge import fields
from bookbridge.cli import main
from bookbridge.tools import importer, lists, show, vcards
from tests.helpers import OAKHAM, SELL, books


class Fields(unittest.TestCase):
    def test_numbers(self):
        for text in ("07700 900 118", "+44 7700 900118", "0044 7700-900118"):
            self.assertEqual("+447700900118", fields.phone(text))
        self.assertEqual("+35315550182", fields.phone("+353 1 555 0182"))
        self.assertEqual(("07700 900118", "+35315550182"), (fields.spoken("+447700900118"), fields.spoken("+35315550182")))
        with self.assertRaises(ValueError):
            fields.phone("ask Marit")

    def test_clean(self):
        self.assertEqual({"name": "Marit Oakham", "emails": ["marit@oakhamdairy.example"], "tags": ["dairy"]},
                         fields.clean({"name": " Marit  Oakham", "emails": ["Marit@OakhamDairy.example "], "tags": ["Dairy", "dairy"]}))
        with self.assertRaises(ValueError):
            fields.clean({"fax": "none"})


class Tools(unittest.TestCase):
    def setUp(self):
        self.desk, self.rounds, _ = books()
        self.oakham, self.sell = self.desk.add(**OAKHAM), self.desk.add(**SELL)

    def test_find(self):
        self.assertEqual([self.oakham["id"]], [entry["id"] for entry in show.find(self.desk, "netherwell")])
        self.assertEqual([self.sell["id"]], [entry["id"] for entry in show.find(self.desk, "07700 900541")])
        self.assertIn("phones  07700 900118, 01632 960233  (2026-11-02T08:00:00Z)", show.page(self.oakham))

    def test_card(self):
        self.assertEqual([("Cold Barrow", [("Pieter Sell", "07700 900541", "horses")]),
                          ("Netherwell", [("Marit Oakham", "07700 900118", "dairy")])], lists.on_call(self.desk))

    def test_cuts(self):
        self.assertEqual([], lists.cuts(self.desk, self.rounds))
        self.desk.edit(self.sell["id"], notes="mare " * 40)
        self.assertEqual([(self.sell["id"], ["notes"])], [(entry["id"], short) for entry, short in lists.cuts(self.desk, self.rounds)])

    def test_twins(self):
        other = self.desk.add(name="P. Sell", phones=["07700 900 541"])
        self.assertEqual([(other["id"], self.sell["id"], "number")],
                         [(first["id"], second["id"], why) for first, second, why in lists.twins(self.desk)])

    def test_vcards(self):
        text = vcards.card(self.oakham)
        self.assertIn("N:Oakham;Marit;;;\r\n", text)
        self.assertIn("TEL;TYPE=pref:+447700900118\r\n", text)
        long = vcards.card(self.desk.edit(self.sell["id"], notes="Stute über den Hof führen, " * 9))
        self.assertTrue(all(len(line.encode()) <= 75 for line in long.split("\r\n")))
        self.assertIn("NOTE:" + ("Stute über den Hof führen\\, " * 9).strip(), long.replace("\r\n ", ""))


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_it(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--data", str(self.folder), *argv])
        return code, out.getvalue(), err.getvalue()

    def test_import_sync_show(self):
        file = self.folder / "people.csv"
        file.write_text("name,town,phones,emails\nMarit Oakham,Netherwell,07700 900118;01632 960233,marit@oakhamdairy.example\n"
                        "M. Oakham,,,marit@oakhamdairy.example\n", encoding="utf-8")
        self.assertEqual((0, "1 added\nline 3: M. Oakham is there already\n", ""), self.run_it("import", str(file)))
        self.assertIn("1 created\n", self.run_it("sync", "--dry")[1])
        self.assertFalse((self.folder / "state.json").exists())
        self.assertEqual((0, "1 created\n", ""), self.run_it("sync"))
        self.assertIn("-- phones: 1\n", self.run_it("show", "oakham")[1])
        self.assertTrue((self.folder / "sync.log").read_text(encoding="utf-8").endswith(" 1 created\n"))

    def test_a_mistake_in_the_file(self):
        file = self.folder / "people.csv"
        file.write_text("name,phones\nMarit Oakham,07700 900118\nPieter Sell,soon\n", encoding="utf-8")
        self.assertEqual((1, "", "bookbridge: line 3: not a phone number: 'soon'\n"), self.run_it("import", str(file)))
        self.assertFalse((self.folder / "desk.json").exists())

    def test_import_needs_names(self):
        with self.assertRaises(ValueError):
            file = self.folder / "people.csv"
            file.write_text("town\nNetherwell\n", encoding="utf-8")
            importer.read(file)


if __name__ == "__main__":
    unittest.main()
