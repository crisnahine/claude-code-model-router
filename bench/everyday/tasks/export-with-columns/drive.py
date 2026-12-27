"""Runs commands of the shedbook in the folder given, on a copy of the books, and prints a JSON list with
[exit code, stdout, stderr, the file of --out or null] for each. A case is {"argv": [...], "before": text or null}: OUT
in its argv stands for a file, which holds `before` when the command starts."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
payload = json.load(sys.stdin)
real = sys.stdout
os.environ["COLUMNS"] = "500"  # argparse then gives each option one line in --help
sys.path.append(sys.argv[1])
from shedbook.cli import main  # noqa: E402

results = []
with tempfile.TemporaryDirectory() as folder:
    books = os.path.join(folder, "books")
    shutil.copytree(payload["books"], books)
    for number, case in enumerate(payload["cases"]):
        target = os.path.join(folder, f"out-{number}")
        if case.get("before") is not None:
            with open(target, "w", encoding="utf-8", newline="") as fh:
                fh.write(case["before"])
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(["--data", books, "--today", payload["today"],
                             *(target if arg == "OUT" else arg for arg in case["argv"])])
            except SystemExit as stop:
                code = 0 if stop.code is None else stop.code if isinstance(stop.code, int) else 1
            except Exception as error:
                code = f"{type(error).__name__}: {error}"
        after = None
        if os.path.exists(target):
            with open(target, encoding="utf-8", newline="") as fh:
                after = fh.read()
        results.append([code, out.getvalue(), err.getvalue(), after])
print(json.dumps(results), file=real)
