import contextlib
import copy
import io
import json
import tempfile
from pathlib import Path

from fellboard.area import Area
from fellboard.cli import main
from fellboard.log import DayLog

DATA = Path(__file__).resolve().parent.parent / "data"
DAY = "2027-01-16"


def area_data():
    return json.loads((DATA / "area.json").read_text(encoding="utf-8"))


class Office:
    """A folder of its own with an area and logs, and the commands on it."""

    def __init__(self, test, area=None, logs=None):
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "log").mkdir()
        (self.folder / "area.json").write_text(json.dumps(copy.deepcopy(area) or area_data()), encoding="utf-8")
        for day, text in (logs or {}).items():
            (self.folder / "log" / f"{day}.log").write_text(text, encoding="utf-8")
        self.area = Area.load(self.folder)
        self.log = DayLog(self.folder, self.area)

    def __call__(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--data", str(self.folder), *argv])
        return code, (out if code == 0 else err).getvalue().rstrip("\n")
