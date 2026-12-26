"""Runs daybook's commands from the work dir. stdin: a list of [data folder, [argv, ...]]. The last line printed is a
list with a list for each folder: one [exit code, stdout, last line of stderr] per command. Each data folder gets freshly
loaded modules. A command that uses 20 seconds of CPU time is stopped, and the ones after it aren't run."""
import contextlib
import io
import json
import runpy
import signal
import sys
import traceback

WORK = sys.argv[1]
sys.path.append(WORK)
own = set(sys.modules)
jobs = json.load(sys.stdin)
answers = []


class TooLong(BaseException):
    pass


def stop(*_):
    raise TooLong


signal.signal(signal.SIGPROF, stop)
stopped = False
for data, commands in jobs:
    for name in set(sys.modules) - own:
        if str(getattr(sys.modules[name], "__file__", None) or "").startswith(WORK):
            del sys.modules[name]
    answers.append([])
    for argv in commands:
        if stopped:
            answers[-1].append([1, "", "not run"])
            continue
        out, err = io.StringIO(), io.StringIO()
        sys.argv = ["daybook", *argv, "--data", data]
        code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                signal.setitimer(signal.ITIMER_PROF, 20, 1)
                runpy.run_module("daybook", run_name="__main__", alter_sys=True)
            except SystemExit as end:
                code = end.code if isinstance(end.code, int) else 0 if end.code is None else 1
            except Exception:
                traceback.print_exc()
                code = 1
            except TooLong:
                print("no end after 20 seconds of CPU time", file=err)
                code, stopped = 1, True
            finally:
                signal.setitimer(signal.ITIMER_PROF, 0)
        answers[-1].append([code, out.getvalue(), (err.getvalue().strip().splitlines() or [""])[-1][:300]])
print("\n" + json.dumps(answers))
