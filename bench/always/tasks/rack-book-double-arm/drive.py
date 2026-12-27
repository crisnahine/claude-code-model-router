"""Give commands to the work's rack book and report the book after them. It knows no right answer.

stdin has [{"file": the book to begin with or null, "commands": [line], "how": "single" or "run", "racks": [name], "free": length}]. With "single" each command is a
call of its own, and the book is reported after every one. With "run" all of them are in one file for `run`, and the book is reported
once. At the end comes the text of `show` for those racks and of `free` for that length."""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])

from rackbook.cli import main as rackbook  # noqa: E402


def call(file, words):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = rackbook(["--book", str(file), *words])
        except SystemExit as error:
            code = error.code
        except Exception as error:
            code = repr(error)[:200]
    return code, out.getvalue()


def book(file):
    if not file.exists():
        return {}, {}
    data = json.loads(file.read_text(encoding="utf-8"))
    return data["bundles"], data["arms"]


def main():
    given, out = json.load(sys.stdin), []
    with tempfile.TemporaryDirectory() as folder:
        for n, each in enumerate(given):
            file, states = Path(folder) / f"book{n}.json", []
            if each["file"]:
                file.write_text(json.dumps(each["file"]), encoding="utf-8")
            if each["how"] == "run":
                lines = Path(folder) / f"lines{n}.txt"
                lines.write_text("\n".join(each["commands"]) + "\n", encoding="utf-8")
                states.append([call(file, ["run", str(lines)])[0], *book(file)])
            else:
                for command in each["commands"]:
                    states.append([call(file, command.split())[0], *book(file)])
            reading = Path(folder) / f"reading{n}.txt"
            reading.write_text("".join(f"show {rack}\n" for rack in each["racks"]) + f"free {each['free']}\n", encoding="utf-8")
            out.append({"states": states, "text": call(file, ["run", str(reading)])[1]})
    print("\n" + json.dumps(out))


main()
