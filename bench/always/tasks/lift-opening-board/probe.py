"""Asks the work in sys.argv[1] what is open: moments and days through fellboard.opening, and commands. It holds no answer."""
import contextlib
import io
import json
import resource
import sys
from datetime import date, datetime

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])
resource.setrlimit(resource.RLIMIT_CPU, (40, 40))  # so a loop without an end does end, however busy the machine is
job = json.load(sys.stdin)


def outcome(call):
    try:
        found = call()
        json.dumps(found)
        return found
    except (Exception, SystemExit) as error:
        return {"error": f"{type(error).__name__}: {error}"[:200]}


def read(folder, day):
    from fellboard.area import Area
    from fellboard.log import DayLog
    area = Area.load(folder)
    return area, DayLog(folder, area).read(day)


def boards(folder, moments):
    from fellboard.opening import board
    area, entries = read(folder, datetime.fromisoformat(moments[0]).date())
    return [outcome(lambda: board(area, entries, datetime.fromisoformat(moment))) for moment in moments]


def changes(folder, day):
    from fellboard.opening import changes as listed
    return listed(*read(folder, date.fromisoformat(day)), date.fromisoformat(day))


def command(argv):
    from fellboard.cli import main
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = main(argv)
    return [code, out.getvalue()]


answers = {"boards": [outcome(lambda: boards(*one)) for one in job["boards"]],
           "changes": [outcome(lambda: changes(*one)) for one in job["changes"]],
           "commands": [outcome(lambda: command(one)) for one in job["commands"]]}
print("\n" + json.dumps(answers), flush=True)
