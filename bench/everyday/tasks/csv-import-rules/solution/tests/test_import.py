import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tests.helpers import TODAY, customer, store
from tradebook import refs
from tradebook.cli import main
from tradebook.importer import import_file
from tradebook.store import Store

HEAD = "Ref;Name;Street;Postcode;City;Country"
SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def ref(number, branch="ZW"):
    digits = f"{number:04d}"
    return branch + digits + refs.check_digit(branch, digits)


def file_of(*rows, more="", padding=30):
    """A file with a header, the rows, and enough good rows that a few wrong ones don't matter. A row is what
    comes after the country in its line, or the whole line when it begins with a !."""
    lines = [HEAD + more]
    for number, row in enumerate(rows, 1):
        lines.append(row[1:] if row.startswith("!") else f"{ref(number)};Bouw {number};Kade 1;8011 AB;Zwolle;NL{row}")
    lines += [f"{ref(500 + number)};Bouw;Kade 1;8011 AB;Zwolle;NL" for number in range(padding)]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


class ImportTest(unittest.TestCase):
    def take(self, data, *records):
        self.store = store(*records)
        self.result = import_file(data, self.store, TODAY)
        return [(problem["line"], problem["column"], problem["code"]) for problem in self.result["problems"]]

    def codes(self, field, *cells, more="", **changes):
        """The code, or None, for each of these cells in a column."""
        found = {line: code for line, column, code in self.take(file_of(*[f";{cell}" for cell in cells], more=f";{field}"))}
        return [found.get(line) for line in range(2, 2 + len(cells))]

    def test_a_new_customer(self):
        self.assertEqual(self.take(file_of("", padding=0)), [])
        self.assertEqual(self.store.get(ref(1)), customer(ref(1), name="Bouw 1", street="Kade 1", customer_since="2026-03-07", updated_on="2026-03-07"))
        self.assertEqual((self.result["status"], self.result["created"]), ("imported", [ref(1)]))

    def test_changes(self):
        old = [customer(ref(1), phone="+31384210066"), customer(ref(2), parent_ref=ref(1)), customer(ref(3))]
        data = f"ref;phone;parent;city\n{ref(1)};-;;Kampen\n{ref(2)};n/a;<clear>;\n{ref(3)};;;Zwolle\n".encode()
        self.assertEqual(self.take(data, *old), [])
        self.assertEqual((self.result["updated"], self.result["unchanged"]), ([ref(1), ref(2)], [ref(3)]))
        self.assertEqual(self.store.get(ref(1)), dict(old[0], city="Kampen", updated_on="2026-03-07"))
        self.assertEqual(self.store.get(ref(2)), dict(old[1], parent_ref="", updated_on="2026-03-07"))
        self.assertEqual(self.store.get(ref(3)), old[2])

    def test_rules_look_at_the_whole_record(self):
        old = customer(ref(1), credit_limit=900000, payment_days=60, invoice_by="email", email="a@b.example")
        data = f"ref;type;limit;email\n{ref(1)};person;1000;<clear>\n".encode()
        self.assertEqual(self.take(data, old), [(0, "", "too_many_rejected"), (2, "email", "email_needed"), (2, "payment_days", "terms_not_allowed")])

    def test_fields(self):
        self.assertEqual(self.codes("Credit limit", "1.250,5", "1250.00", "1.2500", "€ 250.000", "250.000,01"),
                         [None, "bad_amount", "bad_amount", None, "over_limit"])
        self.assertEqual(self.codes("Since", "7.3.2026", "2026-03-08", "31/04/2024", "07-03-2024"), [None, "date_in_future", "bad_date", "bad_date"])
        self.assertEqual(self.codes("Phone", "038/421 00 66", "0031 (0)38 4210066", "ask Joke"), [None, None, "bad_phone"])
        self.assertEqual([self.store.get(ref(n))["phone"] for n in (1, 2, 3)], ["+31384210066", "+31384210066", ""])
        self.assertEqual(self.codes("E-mail", "A@B.EXAMPLE", "a@b", "a b@c.example", "a@@b.example"), [None, "bad_email", "bad_email", "bad_email"])
        self.assertEqual(self.codes("Terms", "45", "60", "14"), ["bad_value", "terms_not_allowed", None])

    def test_countries(self):
        rows = [f"!{ref(n)};Firm;Street 1;{postcode};City;{country};{vat}" for n, (country, postcode, vat) in enumerate([
            ("belgië", "2000", "BE 0525.458.304"), ("Belgique", "2000", "BE0525458305"), ("BE", "2000", ""), ("Polska", "61147", "PL1234563218"), ("UK", "ec1a1bb", ""),
            ("Mars", "x", "x"), ("CH", "8001", ""), ("DE", "8011 AB", "NL859123456B01")], 1)]
        self.assertEqual(self.take(file_of(*rows, padding=40, more=";VAT ID")), [
            (3, "vat_id", "bad_vat_id"), (4, "vat_id", "vat_needed"), (7, "country", "unknown_country"), (8, "country", "not_served"), (9, "postcode", "bad_postcode"), (9, "vat_id", "vat_country")])
        self.assertEqual([self.store.get(ref(n))["postcode"] for n in (4, 5)], ["61-147", "EC1A 1BB"])

    def test_numbers(self):
        rows = [f"!{number};Firm;Street 1;8011 AB;City;NL" for number in (ref(1).lower(), ref(1), "", "ZW12", "QQ12345", ref(7, "EN"), ref(2)[:-1] + "x")]
        self.assertEqual([code for _, _, code in self.take(file_of(*rows))], ["duplicate_ref", "required", "bad_ref", "unknown_branch", "closed_branch", "bad_ref"])

    def test_parents(self):
        parents = [ref(2), "", ref(1), ref(4), ref(99), ref(7), "x"]
        found = self.take(file_of(*[f";{parent}" for parent in parents], padding=40, more=";Parent"))
        self.assertEqual(found, [(4, "parent_ref", "parent_has_parent"), (5, "parent_ref", "own_parent"), (6, "parent_ref", "unknown_parent"),
                                 (7, "parent_ref", "parent_has_parent"), (8, "parent_ref", "bad_ref")])
        found = self.take(file_of(f";{ref(2)}", f"!{ref(2)};Firm;;8011 AB;City;NL;", more=";Parent"))
        self.assertEqual(found, [(2, "parent_ref", "parent_rejected"), (3, "street", "required")])

    def test_lines(self):
        data = f'\n;;\n{HEAD}\n{ref(1)};"Two\nlines";Kade 1;;Zwolle;NL\n - ;n/a\n{ref(2)};A;B;8011 AB;;NL;;-\n{ref(3)};A;B;8011 AB;C;NL;x\n'.encode()
        self.assertEqual(self.take(data)[1:], [(4, "postcode", "required"), (7, "city", "required"), (8, "", "too_many_cells")])
        self.assertEqual(self.result["rows"], 3)

    def test_files_that_go_back(self):
        self.assertEqual(self.take(b"Ref;Name\r\n\x81\xe9;x\r\n"), [(0, "", "encoding")])
        self.assertEqual(self.take(b"\r\n  \r\n"), [(0, "", "no_header")])
        self.assertEqual(self.take(b"Name;Colour;Firma\r\n"), [(1, "", "unknown_column"), (1, "name", "duplicate_column"), (1, "ref", "missing_column")])
        self.take(file_of(";", *["" for _ in range(4)], padding=0))
        self.assertEqual((self.result["status"], self.result["rejected"]), ("imported", 0))

    def test_samples(self):
        """Every sample is read without a fault of ours, and what goes in keeps the shape of a record."""
        for path in sorted(SAMPLES.glob("*.csv")):
            register = Store.load(str(SAMPLES.parent / "data/customers.json"))
            result = import_file(path.read_bytes(), register, TODAY)
            self.assertEqual(result["status"], "refused" if "returned" in path.name else "imported", path.name)

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as folder:
            folder, out = Path(folder), io.StringIO()
            (folder / "in.csv").write_bytes(file_of(";=1+1", ";@b.example", padding=10, more=";Tel"))
            words = ["--store", str(folder / "store.json"), "--today", "2026-03-07", "import", str(folder / "in.csv"), "--report", str(folder / "out.csv")]
            with redirect_stdout(out):
                codes = [main(words + ["--dry-run"]), (folder / "store.json").exists(), main(words)]
            self.assertEqual(codes, [0, False, 0])
            self.assertEqual(json.loads(out.getvalue().splitlines()[1]), {
                "status": "imported", "rows": 12, "created": 12, "updated": 0, "unchanged": 0, "rejected": 0, "errors": 0, "warnings": 2})
            self.assertEqual(len(Store.load(str(folder / "store.json"))), 12)
            data = (folder / "out.csv").read_bytes()
            self.assertTrue(data.startswith(b"\xef\xbb\xbfline;ref;column;severity;code;value;message\r\n"))
            values = [row["value"] for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter=";")]
            self.assertEqual(values, ["'=1+1", "'@b.example"])
