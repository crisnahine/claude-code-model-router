import contextlib
import io

from skibus.cli import main
from skibus.timetable import Timetable

ALL = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def stops(*pairs):
    return [{"name": name, "minutes": minutes} for name, minutes in pairs]


def timetable(routes, changes=None):
    return Timetable({"season": {"first": "2026-12-12", "last": "2027-04-11"}, "routes": routes}, changes or {})


def output(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()
