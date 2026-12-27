"""Give commands to the work's program and report what it prints and the file after each one. It knows no right answer.

stdin has [{"state": the file to begin with, "commands": [[the time, the words of the command]]}]."""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])

from hub.cli import main as hub  # noqa: E402


def call(file, now, words):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = hub(["--file", str(file), "--now", now, *words])
        except SystemExit as error:
            code = error.code
        except Exception as error:
            code = repr(error)[:200]
    return code, out.getvalue()


def main():
    given, reports = json.load(sys.stdin), []
    with tempfile.TemporaryDirectory() as folder:
        for n, each in enumerate(given):
            file, steps = Path(folder) / f"hub{n}.json", []
            file.write_text(json.dumps(each["state"]), encoding="utf-8")
            for now, words in each["commands"]:
                code, text = call(file, now, words)
                steps.append([code, text, json.loads(file.read_text(encoding="utf-8"))])
            reports.append(steps)
    print("\n" + json.dumps(reports))


main()
