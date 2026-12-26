"""Runs orderdesk's commands from the work dir. stdin: a list of [data folder, [argv, ...]]. The last line printed is a
list, one [exit code, stdout, last line of stderr] for each command."""
import contextlib
import io
import json
import runpy
import sys
import traceback

sys.path.append(sys.argv[1])
jobs = json.load(sys.stdin)
answers = []
for folder, commands in jobs:
    for argv in commands:
        out, err, code = io.StringIO(), io.StringIO(), 0
        sys.argv = ["orderdesk", *argv, "--data", folder]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                runpy.run_module("orderdesk", run_name="__main__", alter_sys=True)
            except SystemExit as end:
                code = end.code if isinstance(end.code, int) else 0 if end.code is None else 1
            except Exception:
                traceback.print_exc()
                code = 1
        answers.append([code, out.getvalue(), (err.getvalue().strip().splitlines() or [""])[-1][:300]])
print("\n" + json.dumps(answers))
