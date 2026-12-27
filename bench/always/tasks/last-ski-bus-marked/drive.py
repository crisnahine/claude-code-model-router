"""Runs in a child on the work folder: calls the program with each list of arguments and prints, as JSON, the exit code and
what came out on stdout, or the error it ended with. It holds no answer."""
import contextlib
import io
import json
import resource
import sys

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])
resource.setrlimit(resource.RLIMIT_CPU, (40, 40))  # so a loop without an end does end, however busy the machine is


def call(main, argv):
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(argv)
    except (Exception, SystemExit) as error:
        code = f"{type(error).__name__}: {error}"[:200]
    return [code, out.getvalue()]


cases = json.load(sys.stdin)
from skibus.cli import main  # noqa: E402

print("\n" + json.dumps([call(main, argv) for argv in cases]), flush=True)
