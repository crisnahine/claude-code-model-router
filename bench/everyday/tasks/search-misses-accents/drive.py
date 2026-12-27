"""Runs oarlist from the work dir. stdin: a list of [data folder, [what is typed, former], ...], [argv, ...]]. The last
line printed is a list with, for each folder, the answers of the members' page and [exit code, stdout, last line of
stderr] of each command."""
import contextlib
import io
import json
import runpy
import sys
import traceback
from urllib.parse import urlencode

WORK = sys.argv[1]
sys.path.append(WORK)
jobs = json.load(sys.stdin)


def page(app, typed, former):
    asked = urlencode({"q": typed, **({"former": "1"} if former else {})})
    said = []
    environ = {"REQUEST_METHOD": "GET", "PATH_INFO": "/members", "QUERY_STRING": asked, "SCRIPT_NAME": "",
               "SERVER_NAME": "localhost", "SERVER_PORT": "80", "wsgi.input": io.BytesIO(), "wsgi.errors": sys.stderr}
    body = b"".join(app(environ, lambda status, headers, *more: said.append(status)))
    return json.loads(body) if said and said[0].startswith("200") else None


def command(argv):
    out, err, code = io.StringIO(), io.StringIO(), 0
    sys.argv = ["oarlist", *argv]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            runpy.run_module("oarlist", run_name="__main__", alter_sys=True)
        except SystemExit as end:
            code = end.code if isinstance(end.code, int) else 0 if end.code is None else 1
        except Exception:
            traceback.print_exc()
            code = 1
    return [code, out.getvalue(), (err.getvalue().strip().splitlines() or [""])[-1][:300]]


answers = []
for folder, typed, commands in jobs:
    pages = []
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            from oarlist.web import App
            app = App(folder)
            pages = [page(app, *one) for one in typed]
        except Exception:
            traceback.print_exc()
    answers.append([pages, [command([*argv, "--data", folder]) for argv in commands]])
print("\n" + json.dumps(answers))
