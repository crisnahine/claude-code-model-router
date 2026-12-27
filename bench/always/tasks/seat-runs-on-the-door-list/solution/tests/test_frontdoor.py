import contextlib
import datetime
import io
import tempfile
import unittest
from pathlib import Path

from frontdoor import doorlist, envelopes, scanners
from frontdoor.cli import main
from frontdoor.export import ExportError, Party, Performance, read_export
from frontdoor.seats import in_order, parse

EXPORT = """The Glass Ferryman;2027-02-12 19:30
ref,name,seat,price,status,delivery
K4821,Nkemdi Aldous,F10,14.00,sold,desk
K4821,Nkemdi Aldous,F9,14.00,sold,desk
K4807,,C3,14.00,sold,post
K4830,Wenna Trask,AA2,9.00,sold,post
K4830,Wenna Trask,B12,14.00,returned,post
K4830,Wenna Trask,Z4,9.00,sold,post
"""


def seats(text):
    return [parse(word) for word in text.split()]


def performance(*parties):
    return Performance("Low Water", datetime.datetime(2027, 3, 5, 20, 0), list(parties))


class FrontDoorTest(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "export.csv"
            path.write_text(text, encoding="utf-8")
            return read_export(path)

    def test_seats_are_ordered_by_row_and_number(self):
        self.assertEqual(in_order(seats("AA1 F10 F9 W2 B3")), seats("B3 F9 F10 W2 AA1"))

    def test_a_word_that_is_no_seat(self):
        for word in ("F", "12", "F0", "ABC1", "F7x", ""):
            with self.assertRaises(ValueError):
                parse(word)

    def test_reads_the_parties(self):
        found = self.read(EXPORT)
        self.assertEqual([(p.ref, p.name, p.pick_up) for p in found.parties],
                         [("K4807", "", False), ("K4821", "Nkemdi Aldous", True), ("K4830", "Wenna Trask", False)])
        self.assertEqual(in_order(found.parties[2].seats), seats("Z4 AA2"))

    def test_an_export_without_a_date(self):
        with self.assertRaises(ExportError):
            self.read("The Glass Ferryman\nref,name\n")

    def test_the_door_list(self):
        self.assertEqual(doorlist.render(self.read(EXPORT)).splitlines(), [
            "STOWBECK HALL   The Glass Ferryman   12.02.2027 19:30   page 1",
            "",
            "Name                      Ref     Seats                             No.",
            "----------------------------------------------------------------------------",
            "(no name)                 K4807   C3                                  1  [ ]",
            "Nkemdi Aldous             K4821   F9 F10                              2  [ ]",
            "Wenna Trask               K4830   Z4 AA2                              2  [ ]",
            "",
            "3 parties, 5 people",
        ])

    def test_many_seats_need_a_second_line(self):
        odd = "C1 C3 C5 C7 C9 C11 C13 C15 C17 C19 C21"
        lines = doorlist.render(performance(Party("K5001", "Bede Orrin", seats(odd), False))).splitlines()
        self.assertEqual(lines[4:6], [
            "Bede Orrin                K5001   C1 C3 C5 C7 C9 C11 C13 C15 C17     11  [ ]",
            "                                  C19 C21",
        ])

    def test_seats_that_follow_on_are_printed_as_a_run(self):
        for given, printed, people in (
            ("F15 F7 F8 F9 F10 F11 F12", "F7-12 F15", 7),
            ("B3 B4", "B3 B4", 2),
            ("B3 B4 B5", "B3-5", 3),
            ("D12 E13 F14", "D12 E13 F14", 3),
            ("Z1 Z2 Z3 AA4 AA5 AA6 AA7", "Z1-3 AA4-7", 7),
        ):
            lines = doorlist.render(performance(Party("K5001", "Bede Orrin", seats(given), True))).splitlines()
            self.assertEqual(lines[4], f"Bede Orrin                K5001   {printed:<32}  {people:>3}  [ ]")
            self.assertEqual(lines[-1], f"1 parties, {people} people")

    def test_runs_are_for_the_door_list_alone(self):
        big = performance(Party("K5001", "Bede Orrin", seats("F7 F8 F9 F10"), True))
        self.assertEqual(envelopes.render(big), "Bede Orrin | K5001 | 05.03. | F7 F8 F9 F10\n")
        self.assertEqual(scanners.render(big), "K5001\tF7 F8 F9 F10\r\n")

    def test_a_page_ends_after_48_lines(self):
        parties = [Party(f"K{n}", f"Name {n}", seats("D4"), False) for n in range(6000, 6045)]
        pages = doorlist.render(performance(*parties)).split("\f")
        self.assertEqual([len(page.splitlines()) for page in pages], [48, 7])
        self.assertTrue(pages[1].startswith("STOWBECK HALL   Low Water   05.03.2027 20:00   page 2\n"))

    def test_the_labels(self):
        self.assertEqual(envelopes.render(self.read(EXPORT)), "Nkemdi Aldous | K4821 | 12.02. | F9 F10\n")

    def test_the_scanner_file(self):
        self.assertEqual(scanners.render(self.read(EXPORT)), "K4807\tC3\r\nK4821\tF9 F10\r\nK4830\tZ4 AA2\r\n")

    def test_a_file_that_is_not_there(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(["list", "nowhere.csv"]), 1)
        self.assertIn("nowhere.csv", err.getvalue())


if __name__ == "__main__":
    unittest.main()
