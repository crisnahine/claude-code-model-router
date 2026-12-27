"""Runs swellbook's commands on the stores that check.py names, in this one process, and tells after each command what it printed
and what it changed in the store. It knows nothing of what is right.

    python3 -I drive.py REPOSITORY < jobs.json"""
import contextlib
import importlib
import io
import json
import resource
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def files(store):
    return {path.relative_to(store).as_posix(): path.read_text(encoding="utf-8", errors="replace")
            for path in sorted(store.rglob("*")) if path.is_file()}


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))  # for commands that never end; the clock says little on a busy machine
    jobs, out = json.load(sys.stdin), sys.stdout
    sys.path.append(sys.argv[1])
    cli = importlib.import_module("swellbook.cli")
    told = []
    for job in jobs:
        store = Path(job["store"])
        before, steps = files(store), []
        for argv in job["steps"]:
            said, errors = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(errors):
                try:
                    code = cli.main(["--store", str(store), *argv])
                except SystemExit as end:
                    code = end.code
                except Exception as error:
                    code = f"{type(error).__name__}: {error}"
            after = files(store)
            steps.append({"code": code, "out": said.getvalue(), "err": errors.getvalue()[-200:],
                          "gone": [name for name in before if name not in after],
                          "wrote": {name: text for name, text in after.items() if before.get(name) != text}})
            before = after
        told.append(steps)
    out.write(json.dumps(told) + "\n")


main()
