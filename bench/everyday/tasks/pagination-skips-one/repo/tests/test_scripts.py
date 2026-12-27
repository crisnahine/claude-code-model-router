import datetime
import io
import json
import tempfile
import unittest
from pathlib import Path

from slipway import cli, ical, screen, server
from tests.support import YARD, YardCase

DATA = Path(__file__).resolve().parent.parent / "data" / "yard.json"


class Output(YardCase):
    def test_the_calendar(self):
        text = ical.calendar(self.api.get, self.now)
        self.assertEqual([line for line in text.split("\r\n") if line.startswith(("SUMMARY", "DTSTART"))], [
            "DTSTART;VALUE=DATE:20261112", "SUMMARY:Merle", "DTSTART;VALUE=DATE:20261130", "SUMMARY:Tender 1",
            "DTSTART;VALUE=DATE:20261130", "SUMMARY:Ørn"])
        self.assertIn("DESCRIPTION:J-15 for Teun Zandt: survey for the insurance\r\n", text)
        self.assertTrue(all(len(line.encode("utf-8")) <= 75 for line in text.split("\r\n")))

    def test_long_lines_are_folded(self):
        folded = ical._folded("SUMMARY:" + "Ørn " * 40)
        self.assertGreater(len(folded.split("\r\n")), 2)
        self.assertEqual(folded.replace("\r\n ", ""), "SUMMARY:" + "Ørn " * 40)

    def test_the_screen_in_the_shed(self):
        self.assertEqual(screen.board(self.api.get).splitlines(), [
            "number  boat        work                      status   due",
            "    15  Ørn         survey for the insurance  open     2026-11-30",
            "    14  Merle       polish hull               open     2026-11-12",
            "    12  Tender 1    replace impeller          open     2026-11-30",
            "    13  la Perdrix  new stern gland           waiting  -"])
        self.assertEqual(screen.table([]), "Nothing.\n")


class Server(YardCase):
    def test_answers(self):
        status, found = server.answer(self.api, "GET", "/jobs?sort=-opened&size=1&status=open")
        self.assertEqual((status, found["entries"][0]["number"], found["total"]), (200, 15, 3))
        self.assertEqual(server.answer(self.api, "GET", "/jobs?after=x")[1]["error"], "bad_token")
        self.assertEqual(server.answer(self.api, "POST", "/jobs/14/hours", b'{"quarters": 1}'), (200, {}))
        self.assertEqual(server.answer(self.api, "POST", "/jobs/14/hours", b"[1]")[0], 400)
        self.assertEqual(server.answer(self.api, "GET", "/boats")[0], 404)


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_command(self, *args):
        out = io.StringIO()
        code = cli.main(["--db", str(self.folder / "try.db"), *map(str, args)], lambda: datetime.datetime(2026, 11, 27, 4), out)
        return code, out.getvalue()

    def test_a_backup_and_back(self):
        self.assertEqual(self.run_command("load", DATA), (0, ""))
        self.assertEqual(self.run_command("backup", self.folder / "again.json"), (0, ""))
        self.assertEqual((self.folder / "again.json").read_text(encoding="utf-8"), DATA.read_text(encoding="utf-8"))

    def test_a_page_and_the_next(self):
        (self.folder / "yard.json").write_text(json.dumps(YARD), encoding="utf-8")
        self.run_command("load", self.folder / "yard.json")
        code, out = self.run_command("list", "parts", "--size", 3, "--sort", "stock")
        self.assertEqual(code, 0)
        self.assertEqual([line.split()[0] for line in out.splitlines()[:4]], ["number", "53", "52", "51"])
        shown, token = out.splitlines()[-1].split(", next: ")
        self.assertEqual(shown, "3 of 4")
        out = self.run_command("list", "parts", "--size", 3, "--sort", "stock", "--after", token)[1]
        self.assertEqual((out.splitlines()[1].split()[0], out.splitlines()[-1]), ("54", "1 of 4"))

    def test_the_calendar_in_a_file(self):
        (self.folder / "yard.json").write_text(json.dumps(YARD), encoding="utf-8")
        self.run_command("load", self.folder / "yard.json")
        self.assertEqual(self.run_command("calendar", self.folder / "crane.ics")[0], 0)
        self.assertEqual((self.folder / "crane.ics").read_bytes().count(b"BEGIN:VEVENT\r\n"), 3)
