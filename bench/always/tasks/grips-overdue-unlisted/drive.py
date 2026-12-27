"""Runs commands of the program in sys.argv[1] on books, and prints for each one the exit code and what it wrote to stdout. The
program is loaded anew for each command, so nothing stays in its memory in between, as at the prompt. ["line", FILE, TEXT] adds a
line to a file instead. It holds no answer."""
import contextlib
import io
import json
import resource
import sys
import tempfile

resource.setrlimit(resource.RLIMIT_CPU, (40, 40))  # so a loop without an end does end, however busy the machine is


def call(argv):
    if argv[2] == "line":
        with open(argv[3], "a", encoding="utf-8") as file:
            file.write(argv[4] + "\n")
        return [0, ""]
    for name in [name for name in sys.modules if name.split(".")[0] == "ropeyard"]:
        del sys.modules[name]
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            from ropeyard.cli import main
            code = main(argv)
    except (Exception, SystemExit) as error:
        code = f"{type(error).__name__}: {error}"[:200]
    return [code, out.getvalue()]


books = json.load(sys.stdin)
sys.path.append(sys.argv[1])
with tempfile.TemporaryDirectory() as cache:
    sys.pycache_prefix = cache  # compiled once, and not next to the work
    answers = [[call(["--book", book, *argv]) for argv in commands] for book, commands in books]
print("\n" + json.dumps(answers), flush=True)
