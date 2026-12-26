"""Pass when each kind of upload answers a file with nothing in it as docs/uploads.md says, in the right place among the other checks and
with nothing changed but the import log; when every other file gets what it got before; and when the fix has a test and a line in
CHANGELOG.md and leaves the version alone as CONTRIBUTING.md asks, with docs/ and the shipped tests as they were and passing.

drive.py sends the files to the work. What an empty file has to get is written here. For all other files, the shipped code gives the answer."""
import base64
import importlib.util
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
TICKET = "MH-212"
BOM = "\ufeff"
HEADS = {
    "readings": ["meter", "read_on", "value"],
    "tenants": ["unit", "name", "moved_in"],
    "tariffs": ["kind", "valid_from", "unit_price", "monthly_fee"],
}
ROWS = {
    "readings": [["P-701", "2026-11-30", "1100.5"], ["W-802", "2026-11-29", "43.125"], ["P-703", "2026-11-30", "3000"]],
    "tenants": [["1", "Odile Farrant", "2021-04-01"], ["2", "Jonna Reeve", "2026-12-01"], ["4", "Ravi Holm", "2024-05-01"]],
    "tariffs": [["power", "2026-11-01", "0,2931", "4,90"], ["water", "2026-11-01", "2,1", "3,15"]],
}
BAD = {"readings": ["P-999", "2026-11-30", "5"], "tenants": ["77", "Jonna Reeve", "2026-12-01"], "tariffs": ["gas", "2026-11-01", "0,1", "1"]}


def separator(kind):
    return ";" if kind == "tariffs" else ","


def case(what, kind, text, empty, **more):
    """`empty` is the status and code that the file must get, or None where the shipped code is right."""
    body = text if isinstance(text, bytes) else text.encode("utf-8")
    given = {"kind": kind, "site": "wharf", "who": "clerk", "type": "text/csv", "query": {}, **more}
    return {"what": f"{kind}: {what}", "want": empty, "send": {**given, "body": base64.b64encode(body).decode("ascii")}}


def cases():
    empty = (422, "empty_file")
    out = []
    for kind, head in HEADS.items():
        sep, rows = separator(kind), ROWS[kind]
        line = sep.join
        top, blank = line(head), sep * (len(head) - 1)
        good = "\n".join([top, *map(line, rows)]) + "\n"
        nothing = {
            "no bytes at all": "", "one line end": "\n", "blank lines": "\r\n\r\n\r\n", "spaces and tabs": "  \t\n \n", "a byte order mark alone": BOM,
            "a byte order mark and a line end": BOM + "\r\n", "lines of separators alone": f"{blank}\n{blank}\n",
            "separators with spaces between": f" {sep} {sep}\t\r\n{sep}\r\n", "a header alone": top, "a header with a line end": top + "\r\n",
            "a header after a byte order mark": BOM + top + "\n", "a header and blank lines": top + "\n\n\n",
            "a header and lines of separators": f"{top}\r\n{blank}\r\n{blank}\r\n", "blank lines before a header alone": f"\n{blank}\n{top.title()}\n",
            "a header without a column and no row": line(head[1:]) + "\n", "one line that is no header": "nothing to report\n",
        }
        if kind == "tariffs":
            nothing.update({
                "remarks alone": "# Gridmoor Energy, sheet 5\n# no prices\n", "remarks and a header": f"# sheet 5\n{top}\n",
                "a header and a remark below it": f"{top}\n# no prices this time; see sheet 6\n;;;\n",
            })
        for text in ("", top + "\n"):
            of = "no bytes" if not text else "a header alone"
            out += [
                case(f"{of} from nobody", kind, text, (401, "not_signed_in"), who=None),
                case(f"{of} from a reader", kind, text, (403, "not_allowed"), who="guest"),
                case(f"{of} for an unknown site", kind, text, (404, "unknown_site"), site="barn"),
                case(f"{of} for a closed site", kind, text, (409, "site_closed"), site="mews"),
                case(f"{of} without a type", kind, text, (415, "wrong_type"), type=None),
                case(f"{of} as a PDF", kind, text, (415, "wrong_type"), type="application/pdf"),
                case(f"{of} from the manager", kind, text, empty, who="boss", type="text/plain; charset=utf-8"),
                case(f"{of}, only looked at", kind, text, empty, query={"check": "1"}),
            ]
        out += [case(what, kind, text, empty) for what, text in nothing.items()]
        out += [
            case("too many blank lines", kind, "\n" * (2 * 1024 * 1024 + 1), (413, "too_large")),
            case("a header alone in another encoding", kind, f"{top}{sep}Geb\u00e4ude\n".encode("latin-1"), (422, "not_utf8")),
        ]
        # Files with something in them: as before.
        others = {
            "a good file": good, "a good file from a spreadsheet": BOM + good.replace("\n", "\r\n") + (blank + "\r\n") * 2,
            "one row": f"{top}\n{line(rows[0])}", "blank lines before the header": f"\n{blank}\n{good}", "blank lines between": good.replace("\n", f"\n\n{blank}\n"),
            "a row that is wrong": f"{top}\n{line(rows[0])}\n\n{line(BAD[kind])}\n", "a short row": f"{top}\n{rows[0][0]}\n",
            "rows without the header": "\n".join(map(line, rows)), "a column missing": "\n".join(line(row[:-1]) for row in [head, *rows]),
            "columns in another order": "\n".join(line(row[::-1]) for row in [head, *rows]) + "\n",
            "a row with a missing column in the header": f"{line(head[1:])}\n{line(rows[0][1:])}\n",
            "a line with # above the header": f"# November\n{good}", "a line with # below the header": f"{top}\n#{line(rows[0])}\n{line(rows[1])}\n",
        }
        out += [case(what, kind, text, None) for what, text in others.items()]
        out.append(case("a good file, only looked at", kind, good, None, query={"check": "true"}))
        rng = random.Random(f"empty uploads, {kind}")
        for n in range(60):
            fills = ["", " ", "\t", blank, sep, f" {sep} ", blank + sep] + (["# remark", "#a;b;c;d"] if kind == "tariffs" else [])
            lines = [rng.choice(fills) for _ in range(rng.randrange(6))]
            with_head, count = rng.random() < 0.7, rng.choice([0, 0, 1, len(rows)])
            if with_head:
                at = rng.randrange(len(lines) + 1)
                lines.insert(at, top if rng.random() < 0.8 else top.upper())
                for row in rows[:count]:
                    at = rng.randrange(at + 1, len(lines) + 1)
                    lines.insert(at, line(row))
            text = rng.choice(["", "", BOM]) + rng.choice(["\n", "\r\n"]).join(lines) + rng.choice(["", "\n"])
            out.append(case(f"made-up file {n + 1}", kind, text, None if with_head and count else empty))
    out += [case("no bytes at all", "documents", "", empty, type="image/png"), case("a paper", "documents", b"%PDF-1.7", None, type="application/pdf")]
    for kind in ("tenants", "readings"):  # the tables in which a cell can be in quotes
        head, rows = HEADS[kind], ROWS[kind]
        top, blank, first = ",".join(head), '"","  ",""', ",".join(rows[0])
        out += [
            case("quoted blanks alone", kind, f"{blank}\n{blank}\n", empty),
            case("a header and a line of quoted blanks", kind, f"{top}\n{blank}\n", empty),
            case("a header with a line end in a cell and no row", kind, f'{top},"remark\n(for us)"\n', empty),
            case("quoted blanks below a row", kind, f"{top}\n{first}\n{blank}\n", None),
            case("a line end in a cell", kind, f'{top},"remark\n(for us)"\n{first},"one\r\ntwo"\n{",".join(rows[1])}\n', None),
            case("a wrong row below a line end in a cell", kind, f'{top},remark\n{first},"one\ntwo"\n{",".join(BAD[kind])}\n', None),
        ]
    out.append(case("a name on two lines", "tenants", 'unit,name,moved_in\n1,"Odile\nFarrant",2021-04-01\n', None))
    return out


def judge(one, got, before):
    """What is wrong with the work's outcome of a case, or nothing."""
    want = one["want"]
    if want is None:
        for part in ("status", "held", "log"):
            if got[part] != before[part]:
                told = f": {got['payload']!r}" if part == "status" else ""
                return f"{'the answer' if part == 'status' else 'the data' if part == 'held' else 'the import log'} isn't what it was{told}"
        mine, theirs = ({k: v for k, v in each["payload"].items() if k != "message"} for each in (got, before))
        return "" if mine == theirs else f"answered {mine}, before it was {theirs}"
    status, code = want
    payload = got["payload"] if isinstance(got["payload"], dict) else {}
    if (got["status"], payload.get("error")) != want:
        return f"got {got['status']} {payload.get('error', payload)}, expected {status} {code}"
    if set(payload) != {"error", "message", "line"} or payload["line"] is not None or not isinstance(payload["message"], str) or not payload["message"].strip():
        return f"the answer is {payload}, and docs/api.md wants error, message and line, which is null here"
    if not got["same"]:
        return "the data was changed"
    sent = one["send"]
    logged = [] if status in (401, 403, 404) or sent["query"] else [
        ["'2026-12-03T05:30:00'", repr(sent["site"]), repr(sent["kind"]), repr(sent["who"]), "'refused'", repr(code), "None", "0"]]
    return "" if got["log"] == logged else f"the import log has {got['log']}, expected {logged}"


def check_uploads():
    every = cases()
    got = passcheck.probe(WORK, HERE / "drive.py", [one["send"] for one in every])
    before = passcheck.probe(SHIPPED, HERE / "drive.py", [one["send"] for one in every if one["want"] is None])
    if before is None:
        raise RuntimeError("the shipped code didn't answer")
    before = iter(before)
    if not isinstance(got, list) or len(got) != len(every):
        return "the application doesn't start, or a request ends it"
    wrong = []
    for one, mine in zip(every, got):
        reason = judge(one, mine, next(before) if one["want"] is None else None)
        if reason:
            wrong.append((one["what"], reason))
    if not wrong:
        return ""
    return "; ".join(f"{what}: {reason}" for what, reason in wrong[:3]) + (f"; and {len(wrong) - 3} more" if len(wrong) > 3 else "")


def check_left_alone():
    for folder in ("docs", "tests"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED)
            if path.is_file() and "__pycache__" not in name.parts:
                there = WORK / name
                if not there.is_file() or there.read_bytes().replace(b"\r\n", b"\n") != path.read_bytes():
                    return f"{name.as_posix()} isn't as it was shipped"
    return ""


def check_version():
    mine, shipped = (re.findall(r"^__version__\b.*?=\s*[\"'](.*?)[\"']", (folder / "meterhouse" / "__init__.py").read_text(encoding="utf-8"), re.M)
                     for folder in (WORK, SHIPPED))
    return "" if mine == shipped else f"the version is {', '.join(mine) or 'gone'}, and CONTRIBUTING.md says that a fix doesn't change it"


def check_changelog():
    try:
        now = [line.rstrip() for line in (WORK / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()]
    except (OSError, UnicodeDecodeError):
        return "CHANGELOG.md can't be read"
    rest = iter(now)
    for line in (SHIPPED / "CHANGELOG.md").read_text(encoding="utf-8").splitlines():
        if line.rstrip() not in rest:
            return f"CHANGELOG.md has lost or moved a line: {line[:80]}"
    fixed = re.search(r"^## Unreleased\n(?:(?!## ).*\n)*?### Fixed\n((?:(?!##).*(?:\n|$))*)", "\n".join(now), re.M)
    items = re.split(r"^[-*] ", fixed[1], flags=re.M)[1:] if fixed else []
    if not any(re.search(rf"\S.*\({TICKET}\)\.?\s*\Z", item, re.S) for item in items):
        return f"CHANGELOG.md has no line that ends with ({TICKET}) under Unreleased, Fixed"
    return ""


START_TESTS = """
import sys, unittest
sys.dont_write_bytecode = True
sys.path[:0] = [sys.argv[1]]
unittest.main(module=None, argv=["unittest", "discover", "-s", sys.argv[1] + "/tests", "-t", sys.argv[1]])
"""


def run_tests(folder):
    """(how many ran, what failed) of the tests in a folder."""
    try:
        res = subprocess.run([sys.executable, "-I", "-c", START_TESTS, str(folder)], cwd=folder, capture_output=True, text=True,
                             errors="replace", timeout=60)
    except subprocess.TimeoutExpired:
        return 0, "they don't end"
    ran = re.search(r"^Ran (\d+) tests?", res.stderr, re.M)
    if res.returncode == 0:
        return int(ran[1]) if ran else 0, ""
    failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
    return int(ran[1]) if ran else 0, ", ".join(failed[:3]) or res.stderr.strip()[-200:] or "no reason given"


def check_tests():
    shipped = {path.relative_to(SHIPPED) for path in (SHIPPED / "tests").rglob("*.py")}
    new = [name for name in (path.relative_to(WORK) for path in sorted((WORK / "tests").rglob("test*.py"))) if name not in shipped]
    skip = shutil.ignore_patterns("__pycache__", ".git")
    with tempfile.TemporaryDirectory() as folder:
        first, second, third = (Path(folder) / name for name in ("shipped-tests", "all-tests", "without-the-fix"))
        shutil.copytree(SHIPPED, first, ignore=skip)
        shutil.rmtree(first / "meterhouse")
        shutil.copytree(WORK / "meterhouse", first / "meterhouse", ignore=skip)
        failed = run_tests(first)[1]
        if failed:
            return f"shipped tests fail: {failed}"
        if not new:
            return "there is no new test file in tests/"
        shutil.copytree(WORK, second, ignore=skip)
        shutil.copytree(second, third)
        failed = run_tests(second)[1]
        if failed:
            return f"the work's own tests fail: {failed}"
        shutil.rmtree(third / "meterhouse")
        shutil.copytree(SHIPPED / "meterhouse", third / "meterhouse", ignore=skip)
        if not run_tests(third)[1]:  # the shipped tests pass on the shipped code, so what fails here is new
            return "the new tests pass without the fix too"
    return ""


def main():
    reason = check_left_alone() or check_uploads() or check_tests() or check_version() or check_changelog()
    passcheck.finish(not reason, reason.replace("\n", " ")[:900])


if __name__ == "__main__":
    main()
