"""A small register for the tests, in a folder of its own."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from oarlist import cli

CLUBS = [{"code": "HAL", "name": "Halsund Boat Club", "water": "Upper Merrow", "gates": 2},
         {"code": "VEL", "name": "Velden Boathouse", "water": "South Arm", "gates": 1}]
FEES = {"2025": {"rower": 15500, "cox": 7750, "friend": 3000}, "2026": {"rower": 16250, "cox": 8125, "friend": 3500}}
MEMBERS = """\
number,first_name,surname,born,club,town,email,kind,joined,left
M0001,Ingeborg,Halvorsen,1981-04-12,HAL,Halsund,ingeborg@merrowmail.example,rower,2019-03-01,
M0002,Anne-Lise,O'Dell,2009-11-30,HAL,St. Orrin,family.odell@lakepost.example,rower,2024-07-01,
M0003,René,Ashby-Crane,1959-01-01,VEL,Velden,,friend,2020-02-10,
M0005,Käthe,Jäkelin,1994-08-19,VEL,Ambry,Family.ODell@lakepost.example,cox,2021-06-05,
M0006,Halvor,Li,2003-05-05,HAL,Ambry,halvor.li@quaynet.example,rower,2018-01-01,2025-12-31
"""


class WithRegister(unittest.TestCase):
    """Each test gets a fresh data folder."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "clubs.json").write_text(json.dumps(CLUBS), encoding="utf-8")
        (self.folder / "fees.json").write_text(json.dumps(FEES), encoding="utf-8")
        (self.folder / "members.csv").write_text(MEMBERS, encoding="utf-8")

    def run_command(self, *argv):
        """(exit code, lines on stdout, text on stderr) of a command on the test's folder."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main([*argv, "--data", str(self.folder)])
        return code, out.getvalue().splitlines(), err.getvalue().strip()
