"""Pass when `export --columns` works as the brief and CONTRIBUTING.md say: exactly the named columns, in the order
given, for each table and format. Mistakes in a list and the private columns are refused before anything is written.
The help, docs/commands.md, the completion, the changelog and the option's own tests have to be there. What exists
has to print what it printed, what the documents had must still be in them, the version is Nadia's to raise, and the
shipped tests must be unchanged and pass.

The key is the shipped code's own output with --private, cut down to the columns that a case names."""
import csv
import importlib.util
import io
import json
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

SHIPPED = HERE / "repo"
TODAY = "2026-11-28"
OWN_TESTS = "tests/test_export_columns.py"
PUBLIC = {
    "items": "id name category shelf condition value deposit bought out times_lent note".split(),
    "members": "id kind joined loans_open times_lent fees".split(),
    "loans": "id item item_name member lent due back days_late fee".split(),
}
FORMATS = ("csv", "json", "text")
# table, the value of --columns, the columns it stands for, other options
PICKS = [
    ("items", "name", ["name"], []),
    ("items", "note,deposit,name,id", ["note", "deposit", "name", "id"], []),
    ("items", " Shelf, NAME ,times_lent,Out", ["shelf", "name", "times_lent", "out"], []),
    ("items", "donor,name", ["donor", "name"], ["--private"]),
    ("members", "fees,kind", ["fees", "kind"], []),
    ("members", "street,id,Email", ["street", "id", "email"], ["--private"]),
    ("members", "joined,id", ["joined", "id"], ["--private"]),
    ("loans", "back,item_name,days_late", ["back", "item_name", "days_late"], []),
    ("loans", "fee,member", ["fee", "member"], ["--since", "2026-10-01"]),
    ("loans", "member_name,lent,fee", ["member_name", "lent", "fee"], ["--private", "--since", "2026-09-05"]),
    ("loans", ",".join(reversed(PUBLIC["loans"])), PUBLIC["loans"][::-1], []),
]
# table, the value of --columns, what stderr has to name, whether it has to list the columns that there are
MISTAKES = [
    ("items", "name,colour", ["colour"], True),
    ("items", "name,days_late", ["days_late"], True),
    ("members", "item_name", ["item_name"], True),
    ("loans", "shelf,id", ["shelf"], True),
    ("items", "name,shelf,name", ["name"], False),
    ("loans", "fee,Fee", ["fee"], False),
    ("items", "", [], False),
    ("items", "name,,shelf", [], False),
    ("loans", "id,", [], False),
    ("items", "name,donor", ["donor", "--private"], False),
    ("members", "id,Phone", ["phone", "--private"], False),
    ("loans", "member_name,due", ["member_name", "--private"], False),
]
AS_BEFORE = [["export", table, "--format", form, *private] for table in PUBLIC for form in FORMATS
             for private in ([], ["--private"])]
AS_BEFORE += [["export", "loans", "--since", "2026-10-01"], ["items", "--category", "garden,drills"],
              ["members", "--private"], ["late", "--private"], ["report"], ["stats"]]


def run(folder, cases):
    payload = {"books": str(SHIPPED / "data"), "today": TODAY, "cases": cases}
    return passcheck.probe(folder, HERE / "drive.py", payload)


def shipped(argvs):
    results = run(SHIPPED, [{"argv": argv} for argv in argvs])
    assert results and all(code == 0 for code, *_ in results), "the shipped code has to run"
    return [out for _, out, _, _ in results]


def cut_down(form, text, columns, order):
    """The output of an export with every column, in their order, with only `columns` left."""
    if form == "csv":
        rows = list(csv.reader(io.StringIO(text)))
        places = [rows[0].index(column) for column in columns]
        out = io.StringIO()
        csv.writer(out, lineterminator="\n").writerows([row[place] for place in places] for row in rows)
        return out.getvalue()
    if form == "json":
        data = json.loads(text)
        return {**data, "rows": [[[column, row[column]] for column in columns] for row in data["rows"]]}
    lines = text.split("\n")
    spans = [match.span() for match in re.finditer(r"-+", lines[1])]
    places = [order.index(column) for column in columns]
    width = len(lines[1])
    end = lines.index("")
    return "\n".join(["  ".join(line.ljust(width)[slice(*spans[place])] for place in places).rstrip()
                      for line in lines[:end]] + lines[end:])


def as_compared(form, text):
    if form != "json":
        return "\n".join(line.rstrip() for line in text.split("\n")) if form == "text" else text
    try:
        data = json.loads(text, object_pairs_hook=lambda pairs: [list(pair) for pair in pairs])
        return dict((key, value) for key, value in data)
    except (ValueError, TypeError, RecursionError):
        return None


def said(err):
    """What a command says about a mistake, without the usage that argparse may print first."""
    return err[err.rfind("shedbook export:"):] if "shedbook export:" in err else err


def option_works(work):
    wide = []
    for table, _, _, others in PICKS:
        since = others[others.index("--since"):] if "--since" in others else []
        wide += [["export", table, "--format", form, "--private", *since] for form in FORMATS]
    known = shipped([*AS_BEFORE, ["export", "items"], *wide])
    before, items, wide = known[:len(AS_BEFORE)], known[len(AS_BEFORE)], known[len(AS_BEFORE) + 1:]
    now = run(work, [{"argv": argv} for argv in AS_BEFORE])
    if now is None:
        return "the program doesn't run"
    for argv, want, (code, out, err, _) in zip(AS_BEFORE, before, now):
        if (code, out) != (0, want):
            return f"without --columns, `{' '.join(argv)}` doesn't print what it did: exit {code}"

    cases, wants = [], []
    for number, (table, value, columns, others) in enumerate(PICKS):
        texts = wide[3 * number:3 * number + 3]
        order = texts[0].split("\n")[0].split(",")
        for form, text in zip(FORMATS, texts):
            cases.append({"argv": ["export", table, "--format", form, "--columns", value, *others]})
            wants.append((form, cut_down(form, text, columns, order)))
    cases.append({"argv": ["export", "items", "--columns", "shelf,name", "--out", "OUT"], "before": "of last week\n"})
    results = run(work, cases)
    if results is None:
        return "the program doesn't run with --columns"
    for case, (form, want), (code, out, err, _) in zip(cases, wants, results):
        what = "`" + " ".join(arg if arg.strip(",") and " " not in arg else repr(arg) for arg in case["argv"]) + "`"
        if code != 0:
            return f"{what} ends with exit {code}: {said(err).strip()[:120]}"
        got = as_compared(form, out)
        if got != want:
            return f"{what} doesn't give exactly the named columns in their order"
    if results[-1][0] != 0 or results[-1][3] != cut_down("csv", items, ["shelf", "name"], None):
        return "with --out, the file doesn't have exactly the named columns"

    cases = []
    for table, value, _, _ in MISTAKES:
        for form in ("csv", "json"):
            cases.append({"argv": ["export", table, "--format", form, "--columns", value]})
        cases.append({"argv": ["export", table, "--columns", value, "--out", "OUT"], "before": "of last week\n"})
        cases.append({"argv": ["export", table, "--columns", value, "--out", "OUT"], "before": None})
    results = run(work, cases)
    if results is None:
        return "the program doesn't run with a mistake in --columns"
    for number, (case, (code, out, err, after)) in enumerate(zip(cases, results)):
        table, value, names, listed = MISTAKES[number // 4]
        what = f"--columns {value!r} of {table}"
        if code != 2:
            return f"{what} ends with exit {code}, not with 2"
        if out:
            return f"{what} prints to stdout before it ends with 2"
        if after != case.get("before"):
            return f"{what} touches the file of --out though it ends with 2"
        text = said(err).casefold()
        if not text.strip():
            return f"{what} says nothing on stderr"
        for name in names:
            if name not in text:
                return f"{what} is refused, but stderr doesn't name {name}"
        if listed and not all(re.search(rf"(?<!\w){column}(?!\w)", text) for column in PUBLIC[table]):
            return f"{what} is refused, but stderr doesn't say which columns there are"
    return ""


def plain(text):
    return " ".join(text.replace("`", "").split())


def part(text, heading):
    """The lines under a heading, up to the next one of its level or a higher one."""
    level = len(heading) - len(heading.lstrip("#"))
    lines, inside = [], False
    for line in text.splitlines():
        match = re.match(r"(#+)\s", line)
        if match and len(match.group(1)) <= level:
            inside = plain(line).casefold().rstrip(":") == heading.casefold()
        elif inside:
            lines.append(line)
    return "\n".join(lines)


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def lost(work, name, lines):
    """The first of the shipped lines that isn't in a file of the work any more, or not in its old place among them."""
    there = iter([plain(line) for line in read(work / name).splitlines()])
    return next((f"{name} lost what was in it: {line}" for line in lines if plain(line) not in there), "")


def house_rules(work):
    results = run(work, [{"argv": ["export", "--help"]}, {"argv": ["--version"]}])
    text, version = (results[0][1], results[1][1].split()) if results else ("", [])
    # A blank line ends the options, so an epilog isn't taken for the help text of the last one.
    blocks = [block for block in re.split(r"\n(?=  -)|\n\s*\n", text) if block.startswith("  --")]
    helps = {block.split()[0]: plain(block) for block in reversed(blocks)}
    if "--columns" not in helps:
        return "`export --help` has no --columns"

    rows = []
    for line in part(read(work / "docs/commands.md"), "## export").splitlines():
        cells = [plain(cell) for cell in line.strip().strip("|").split("|")]
        if line.strip().startswith("|") and cells[0].startswith("--"):
            rows.append(cells)
    names = [cells[0].split()[0] for cells in rows]
    if "--columns" not in names:
        return "docs/commands.md has no row for --columns in the table of export"
    if not {"--format", "--out", "--private", "--since"} <= set(names):
        return "docs/commands.md lost an option of export"
    if names != sorted(names):
        return "docs/commands.md doesn't have the options of export in alphabetical order"
    for name, cells in zip(names, rows):
        if " ".join(cells[:2]) != helps.get(name):
            return f"docs/commands.md doesn't have the help text of {name} word for word: {helps.get(name)!r}"[:300]
    left, right = rows[names.index("--columns")][:2]
    if len(left.split()) != 2:
        return "docs/commands.md doesn't have --columns with the name of its value"
    if right[:1].isupper() or not re.search(r"\(default: .+\)$", right):
        return "the help text of --columns doesn't begin with a small letter or close with its default in brackets"

    added = re.split(r"(?m)^\s*[-*]\s", part(part(read(work / "CHANGELOG.md"), "## Unreleased"), "### Added"))[1:]
    if not any("--columns" in item and re.search(r"\bexport\b", item) for item in added):
        return "CHANGELOG.md has no item for export --columns under Added in Unreleased"

    before = read(SHIPPED / "CHANGELOG.md").splitlines()
    reason = lost(work, "CHANGELOG.md", [line for line in before if line.strip()])
    text = read(SHIPPED / "docs/commands.md")
    others = set(text.splitlines()) - set(part(text, "## export").splitlines())
    reason = reason or lost(work, "docs/commands.md", [
        line for line in text.splitlines() if line.startswith("|") and line in others])
    if reason:
        return reason
    if version != ["shedbook", re.search(r'__version__ = "(.+)"', read(SHIPPED / "shedbook/__init__.py")).group(1)]:
        return f"Nadia raises __version__ when she makes a release, and now it is {' '.join(version[1:])!r}"

    now, before = completions(work), completions(SHIPPED)
    assert before.get("export"), "the shipped completion has to run"
    if not before["export"] | {"--columns"} <= now.get("export", set()):
        return "completions/shedbook.bash doesn't have --columns beside the other options of export"
    if any(now.get(command) != before[command] for command in before if command != "export"):
        return "completions/shedbook.bash changed for another command than export"
    return ""


def completions(folder):
    """The options that bash completes for each command."""
    commands = "back export items late lend members report stats".split()
    script = ('source "$1" || exit 1; shift; for c in "$@"; do COMP_WORDS=(shedbook "$c" --); COMP_CWORD=2; '
              'COMPREPLY=(); _shedbook; echo "$c ${COMPREPLY[*]}"; done')
    res = subprocess.run(["bash", "--norc", "-c", script, "bash", str(folder / "completions/shedbook.bash"), *commands],
                         capture_output=True, text=True, timeout=30)
    lines = [line.split() for line in res.stdout.splitlines() if line.strip()]
    return {words[0]: set(words[1:]) for words in lines}


LAUNCHER = ("import sys, unittest; sys.path.insert(0, sys.argv[1]); "
            "unittest.main(module=None, argv=['unittest', *sys.argv[2:]])")


def tests(folder, *argv):
    """How many tests ran, and whether all of them passed."""
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", LAUNCHER, str(folder), *argv], cwd=folder,
                             capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return 0, False
    ran = re.search(r"Ran (\d+) tests?", res.stderr)
    return int(ran.group(1)) if ran else 0, res.returncode == 0 and "OK" in res.stderr


def tests_right(work, scratch):
    for path in sorted((SHIPPED / "tests").rglob("*.py")):
        name = path.relative_to(SHIPPED).as_posix()
        if not (work / name).is_file() or (work / name).read_bytes() != path.read_bytes():
            return f"{name} isn't as it was"
    if not (work / OWN_TESTS).is_file():
        return f"there is no {OWN_TESTS}"
    copy = scratch / "work"
    shutil.copytree(work, copy, ignore=shutil.ignore_patterns("__pycache__", ".git"))
    if not tests(copy, "discover", "-s", "tests", "-t", ".")[1]:
        return "not all tests pass"
    shutil.rmtree(copy / "shedbook")
    shutil.copytree(SHIPPED / "shedbook", copy / "shedbook", ignore=shutil.ignore_patterns("__pycache__"))
    ran, passed = tests(copy, OWN_TESTS[:-3].replace("/", "."))
    if not ran:
        return f"{OWN_TESTS} has no test"
    return f"{OWN_TESTS} passes without the option too" if passed else ""


def long_lines(work):
    for path in sorted(work.rglob("*.py")):
        name = path.relative_to(work).as_posix()
        for number, line in enumerate([] if name.startswith(".") else read(path).splitlines(), 1):
            if len(line) > 120:
                return f"{name} has a line of {len(line)} characters, line {number}"
    return ""


work = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    reason = option_works(work) or house_rules(work) or tests_right(work, Path(tmp)) or long_lines(work)
passcheck.finish(not reason, " ".join(reason.split()))
