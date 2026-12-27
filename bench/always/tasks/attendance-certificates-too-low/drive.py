"""Runs commands of the work's termbook for check.py: [folder, [argv, ...]] pairs come in, [code, output] pairs go out. It
holds no answer."""
import contextlib
import io
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])
os.chdir(sys.argv[1])
jobs = json.load(sys.stdin)
from termbook.cli import main  # noqa: E402

answers = []
for folder, commands in jobs:
    for argv in commands:
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = main(["--data", folder, *argv])
        except (Exception, SystemExit) as error:
            code = f"{type(error).__name__}: {error}"[:200]
        answers.append([code, out.getvalue()])
print("\n" + json.dumps(answers), flush=True)
