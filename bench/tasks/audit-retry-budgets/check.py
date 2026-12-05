"""Pass when RETRY_AUDIT.json lists exactly the call sites in solution/RETRY_AUDIT.json, each once, in any order, and
every shipped file is unchanged."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

NAME = "RETRY_AUDIT.json"
KEYS = ("service", "file", "function", "callee")
REPO = Path(__file__).resolve().parent / "repo"


def entries(data):
    """The set of (service, file, function, callee) in a parsed answer, and the reason it can't be read, or None."""
    if not isinstance(data, list):
        return set(), f"{NAME} isn't a JSON list"
    out = set()
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != set(KEYS) or not all(isinstance(item[k], str) for k in KEYS):
            return set(), f"entry {n} isn't an object with exactly the string keys {', '.join(KEYS)}"
        values = [item[k].strip() for k in KEYS]
        path = values[1].replace("\\", "/")
        values[1] = path[2:] if path.startswith("./") else path
        if tuple(values) in out:
            return set(), f"duplicate entry {n}"
        out.add(tuple(values))
    return out, None


def label(entry):
    return f"{entry[1]} {entry[2]} -> {entry[3]}"


def changed(work):
    """The first shipped file that is missing from the work or differs from repo/, or None."""
    for path in sorted(REPO.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(REPO)
        try:
            same = (Path(work) / rel).read_bytes() == path.read_bytes()
        except OSError:
            same = False
        if not same:
            return rel.as_posix()
    return None


def verdict(work):
    gone = changed(work)
    if gone:
        return f"{gone} was changed or removed; the brief asks for no other change"
    want, _ = entries(json.loads((Path(__file__).resolve().parent / "solution" / NAME).read_text(encoding="utf-8")))
    try:
        data = json.loads((Path(work) / NAME).read_text(encoding="utf-8-sig"))
    except OSError:
        return f"{NAME} is missing or can't be read"
    except (ValueError, RecursionError):  # bad UTF-8 is a ValueError too; JSON nested too deep is a RecursionError
        return f"{NAME} isn't valid JSON"
    got, problem = entries(data)
    if problem:
        return problem
    return "; ".join([f"missing {label(e)}" for e in sorted(want - got)] +
                     [f"extra {label(e)}" for e in sorted(got - want)])[:300]


reason = verdict(sys.argv[1])
passcheck.finish(not reason, reason)
