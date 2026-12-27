"""Plays histories on the fishhall in sys.argv[1] and prints what its commands print. It knows no right answer.

The payload is a list of {"folder", "steps"}. A step is ["add", file, text], which writes to the journal as the scales and
clocks do, or ["run", argument, ...], a command of the office on that folder."""
import contextlib
import io
import json
import os
import signal
import sys
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])


def run(cli, folder, argv):
    said, wrong = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(wrong):
        try:
            code = cli.main(["--data", folder, *argv])
        except SystemExit as end:
            code = end.code
        except Exception as error:
            return [f"{type(error).__name__}: {error}"[:200]]
    return said.getvalue().splitlines() if not code else [f"ends with {code}: {wrong.getvalue().strip()}"[:200]]


def end_in_time(cpu=60, awake=150):
    """Ends this process after so many seconds of work, or of waiting. While a busy machine has stopped it, neither goes on."""
    def count():
        for _ in range(awake):
            time.sleep(1)
        os._exit(1)

    signal.setitimer(signal.ITIMER_PROF, cpu)
    threading.Thread(target=count, daemon=True).start()


def main():
    end_in_time()
    from fishhall import cli
    found = []
    for play in json.load(sys.stdin):
        said = []
        for what, *rest in play["steps"]:
            if what == "run":
                said.append(run(cli, play["folder"], rest))
            else:
                with open(Path(play["folder"]) / "journal" / rest[0], "a", encoding="utf-8") as file:
                    file.write(rest[1])
        found.append(said)
    print()
    print(json.dumps(found))


main()
