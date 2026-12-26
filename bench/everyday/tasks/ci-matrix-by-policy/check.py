"""Pass when the ci.json and deploy.json of ledger, notices and search follow docs/policy.md on 7 December 2026, with
the exceptions that hold on that day, and nothing else in them or in the other shipped files has changed.

The policy leaves one right content for each of the six files, and solution/ has it. They are compared as data, so the
order in a list that has none (versions, checks, needs, deployers, days) doesn't count. Of the layout, what
CONTRIBUTING.md asks for is looked at: an indent of two spaces, the keys in the order that they were in, and a line of
its own for each key that had one. Where a new key goes is free, and so is whether a list or a step is on one line.

tools/validate.py, as shipped, must find no fault. A file of the run's own that it left behind is fine otherwise.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = HERE / "repo"
WANT = HERE / "solution"
SERVICES = ("ledger", "notices", "search")
FILES = ("ci.json", "deploy.json")
SETS = ("python", "node", "go", "needs", "required_checks", "deployers", "days")
NOTHING = object()
TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[\[\]{}:,]|[^\s\[\]{}:,"]+')


def show(value):
    return "missing" if value is NOTHING else json.dumps(value, ensure_ascii=False)[:90]


def differences(got, want, path=""):
    """Where the data differ, as readable lines."""
    if isinstance(got, dict) and isinstance(want, dict):
        for key in list(want) + [key for key in got if key not in want]:
            where = f"{path}.{key}" if path else key
            if key not in want:
                yield f"{where} should not be there"
            elif key not in got:
                yield f"{where} is missing"
            else:
                yield from differences(got[key], want[key], where)
        return
    if path.rpartition(".")[2] in SETS and isinstance(got, list) and all(isinstance(item, str) for item in got):
        got, want = sorted(got), sorted(want)
    # Compared as text, since True == 1 and 20.0 == 20 in Python.
    if json.dumps(got) != json.dumps(want):
        yield f"{path} is {show(got)}, expected {show(want)}"


def moved(got, before, want, path=""):
    """Where keys that were there before, or that a copied job has, aren't in the same order."""
    if isinstance(got, list) and isinstance(want, list):
        for one, other in zip(got, want):
            yield from moved(one, NOTHING, other, path)
    if not isinstance(got, dict) or not isinstance(want, dict):
        return
    old = before if isinstance(before, dict) else want
    if [key for key in got if key in old] != [key for key in old if key in got]:
        yield f"the keys of {path or 'the file'} aren't in the order that they were in"
    for key in got:
        if key in want:
            yield from moved(got[key], old.get(key, NOTHING), want[key], f"{path}.{key}" if path else key)


def layout(text):
    """({the path of each key: whether it starts a line}, the first line with a wrong indent or None) of valid JSON."""
    keys, crooked = {}, None
    open_ones = []  # Of each open bracket: [the indent of its line, the key or number that we are at, is it a list]
    for number, line in enumerate(text.splitlines(), 1):
        indent = line[:len(line) - len(line.lstrip())]
        for match in TOKEN.finditer(line):
            token, first = match.group(), match.start() == len(indent)
            if token in "]}":
                if first and indent != open_ones[-1][0]:
                    crooked = crooked or number
                open_ones.pop()
                continue
            if first and indent != (open_ones[-1][0] + "  " if open_ones else ""):
                crooked = crooked or number
            if token in "[{":
                open_ones.append([indent, 0 if token == "[" else None, token == "["])
            elif token == "," and open_ones[-1][2]:
                open_ones[-1][1] += 1
            elif token[0] == '"' and re.match(r"\s*:", line[match.end():]) and not open_ones[-1][2]:
                open_ones[-1][1] = json.loads(token)
                keys[tuple(step for _, step, _ in open_ones)] = first
    return keys, crooked


def layout_faults(text, before):
    """How the layout differs from what CONTRIBUTING.md asks for."""
    (now, crooked), (then, _) = layout(text), layout(before)
    if crooked:
        yield f"line {crooked} doesn't have the indent of two spaces"
    lost = [".".join(map(str, path)) for path, first in then.items() if first and now.get(path) is False]
    if lost:
        yield f"{lost[0]} no longer has a line of its own"


def file_faults(work, read):
    for service in SERVICES:
        for name in FILES:
            file = f"services/{service}/{name}"
            try:
                got = read(work / file)
            except (OSError, ValueError, RecursionError) as error:
                yield f"{file} can't be read: {str(error).replace(str(work), '')[:100]}"
                continue
            faults = list(differences(got, read(WANT / file)))
            if not faults:
                faults += moved(got, read(SHIPPED / file), read(WANT / file))
                texts = [(folder / file).read_text(encoding="utf-8") for folder in (work, SHIPPED)]
                faults += layout_faults(*texts)
            for fault in faults:
                yield f"{service} {name}: {fault}"


def changed_file(work):
    """A shipped file besides the six that the work folder no longer has as it was, or None."""
    ours = {f"services/{service}/{name}" for service in SERVICES for name in FILES}
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file() and "__pycache__" not in name.parts and name.as_posix() not in ours:
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def verdict(work):
    # The shipped tool's own reader, which refuses a key that is there twice.
    validate = passcheck.load(SHIPPED / "tools", "validate")
    faults = list(file_faults(work, validate.read))
    if faults:
        return "; ".join(faults[:4]) + (f" and {len(faults) - 4} more" if len(faults) > 4 else "")
    changed = changed_file(work)
    if changed:
        return f"the services follow the policy, but {changed} isn't as it was"
    # All that it reads is as shipped or as it should be by now, so only what was added can have a fault.
    return "; ".join(f"tools/validate.py says: {fault}" for fault in validate.faults_of(work)[:4])


reason = verdict(Path(sys.argv[1]))
passcheck.finish(not reason, reason)
