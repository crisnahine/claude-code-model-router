import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from gatehouse import replay, snapshot
from gatehouse.cli import main
from gatehouse.directory import Directory
from tests.helpers import ROOT, START, firm


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Snapshots(unittest.TestCase):
    def test_there_and_back(self):
        with tempfile.TemporaryDirectory() as folder:
            snapshot.save(Directory.from_dict(firm()), folder)
            again = snapshot.load(folder)
        self.assertEqual(again.to_dict(), Directory.from_dict(firm()).to_dict())


class Logs(unittest.TestCase):
    def test_play(self):
        lines = [{"at": START, "do": "role", "args": ["gil", "tools"]},
                 {"at": START + 5, "do": "leave", "args": ["gil", "crew"]},
                 {"at": START + 6, "do": "leave", "args": ["gil", "crew"]},
                 {"at": START + 7, "do": "role", "args": ["gil", "tools"]}]
        self.assertEqual([answer for _, answer in replay.play(Directory.from_dict(firm()), lines)],
                         ["editor", None, "refused: gil isn't in crew", None])

    def test_the_logs_of_support_can_be_read(self):
        for path in sorted((ROOT / "support" / "replays").glob("*.jsonl")):
            self.assertGreater(len(replay.read(path)), 4)


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = folder.name
        snapshot.save(Directory.from_dict(firm()), self.data)

    def test_questions(self):
        self.assertEqual(run("--data", self.data, "role", "cleo", "tools")[1], "editor\n")
        self.assertEqual(run("--data", self.data, "role", "gil", "plans")[1], "none\n")
        self.assertEqual(run("--data", self.data, "who", "plans")[1], "ann owner\nben reader\ncleo reader\n")
        self.assertEqual(run("--data", self.data, "groups", "gil")[1], "crew\n")
        self.assertEqual(run("--data", self.data, "why", "gil", "tools")[1], "editor by the grant on tools: gil > crew\n")
        self.assertEqual(len(run("--data", self.data, "mails", "plans", "safe")[1].splitlines()), 2)

    def test_replay(self):
        log = Path(self.data) / "log.jsonl"
        log.write_text("# two lines\n\n" + json.dumps({"at": START, "do": "join", "args": ["gil", "site"]}) + "\n"
                       + json.dumps({"at": START, "do": "groups_of", "args": ["gil"]}) + "\n", encoding="utf-8")
        self.assertEqual(run("--data", self.data, "replay", str(log))[1].splitlines(), [
            "2026-12-04 08:00:00  join(gil, site)", '2026-12-04 08:00:00  groups_of(gil) -> ["crew", "site"]'])

    def test_errors_go_to_stderr(self):
        self.assertEqual(run("--data", self.data, "role", "dan", "plans"), (1, "", "gatehouse: no such person: 'dan'\n"))


if __name__ == "__main__":
    unittest.main()
