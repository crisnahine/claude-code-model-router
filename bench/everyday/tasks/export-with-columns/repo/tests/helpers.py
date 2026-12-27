"""A small library for the tests: five items, three members and six loans, in a folder of their own."""
import contextlib
import io
import os
import tempfile
import unittest

from shedbook.cli import main

ITEMS = """\
id,name,category,shelf,condition,value,deposit,bought,donor,note
T001,Cordless drill,drills,A1,good,85.00,20.00,2020-03-14,,"Two batteries, one charger"
T002,Step ladder,ladders,C1,good,48.00,0.00,2019-06-01,Hester Mossop,
T003,Carpet cleaner,cleaning,E1,worn,230.00,50.00,2021-10-09,,Hoover the carpet before you use it
T004,Tenon saw,saws,B3,broken,18.00,0.00,2019-06-01,Wilf Pennock,
T005,Hammer drill,drills,A1,new,110.00,1.00,2026-01-10,,
"""
MEMBERS = """\
id,name,kind,joined,email,phone,street
M001,Hester Mossop,standard,2019-05-18,hester@example.org,01200 4960001,4 Mill Lane
M002,Wilf Pennock,concession,2020-02-08,,01200 4960002,17 The Green
M003,Tarnbrook Allotments,group,2022-04-23,plots@example.org,01200 4960003,1 Quarry Bank
"""
LOANS = """\
id,item,member,lent,due,back
L0001,T001,M001,2026-03-04,2026-03-11,2026-03-11
L0002,T003,M002,2026-03-07,2026-03-14,2026-03-21
L0003,T002,M003,2026-03-14,2026-03-21,2026-03-25
L0004,T001,M003,2026-04-01,2026-04-08,
L0005,T005,M001,2026-04-04,2026-04-11,
L0006,T003,M002,2026-04-11,2026-04-22,
"""
TODAY = "2026-04-18"


class ShedCase(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        for name, text in (("items", ITEMS), ("members", MEMBERS), ("loans", LOANS)):
            self.put(f"{name}.csv", text)

    def path(self, name):
        return os.path.join(self.folder, name)

    def put(self, name, text):
        with open(self.path(name), "w", encoding="utf-8", newline="") as fh:
            fh.write(text)

    def text(self, name):
        with open(self.path(name), encoding="utf-8", newline="") as fh:
            return fh.read()

    def shedbook(self, *argv, today=TODAY):
        """Runs a command, and gives its exit code, stdout and stderr."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(["--data", self.folder, "--today", today, *argv])
            except SystemExit as stop:  # argparse ends this way
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def output(self, *argv, today=TODAY):
        """The stdout of a command that has to work."""
        code, out, err = self.shedbook(*argv, today=today)
        self.assertEqual((code, err), (0, ""))
        return out
