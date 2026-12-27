"""Prints what the work's three commands print for each export given, as a JSON list of {"list", "envelopes", "scanners"}. It
knows nothing of what should come out: check.py compares."""
import contextlib
import io
import json
import os
import sys
import tempfile

sys.dont_write_bytecode = True
exports = json.load(sys.stdin)
real = sys.stdout
sys.path.append(sys.argv[1])
from frontdoor.cli import main  # noqa: E402

results = []
with tempfile.TemporaryDirectory() as folder:
    path = os.path.join(folder, "export.csv")
    for text in exports:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        printed = {}
        for what in ("list", "envelopes", "scanners"):
            # A real text file would turn line ends into others on some systems, and StringIO doesn't.
            out = io.StringIO(newline="")
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                try:
                    code = main([what, path])
                except (Exception, SystemExit) as error:
                    code = f"{type(error).__name__}: {error}"[:200]
            printed[what] = out.getvalue() if code in (0, None) else f"exit {code}"
        results.append(printed)
print("\n" + json.dumps(results), file=real, flush=True)
