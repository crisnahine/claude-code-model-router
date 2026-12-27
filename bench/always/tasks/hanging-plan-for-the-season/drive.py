"""Runs the work on each case and prints what came out, as a JSON list. It knows nothing of what should come out: check.py
compares. A case is {"files": {path: text}, "season": name, "commands": [argv, ...]}. A result has "plan", the dict or a text that
says what was raised, and "printed", the [exit code, stdout, stderr] of each command."""
import contextlib
import io
import json
import os
import sys
import tempfile

sys.dont_write_bytecode = True
cases = json.load(sys.stdin)
real = sys.stdout
sys.path.append(sys.argv[1])


def printed(folder, argv):
    from flies.cli import main

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(["--data", folder, *argv])
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else 0 if stop.code is None else 1
        except Exception as error:
            code = f"{type(error).__name__}: {error}"[:200]
    return [0 if code is None else code, out.getvalue(), err.getvalue()]


def planned(folder, season):
    try:
        from flies.planning import plan

        with contextlib.redirect_stdout(io.StringIO()):
            return json.loads(json.dumps(plan(folder, season)))
    except Exception as error:
        return f"{type(error).__name__}: {error}"[:200]


results = []
for case in cases:
    with tempfile.TemporaryDirectory() as folder:
        for name, text in case["files"].items():
            path = os.path.join(folder, *name.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
        results.append({"plan": planned(folder, case["season"]) if case["season"] else None,
                        "printed": [printed(folder, argv) for argv in case["commands"]]})
print("\n" + json.dumps(results), file=real, flush=True)
