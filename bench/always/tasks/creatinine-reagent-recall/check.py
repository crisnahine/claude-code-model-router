"""Pass when RECALL.json gives each sample that policy/recalls.md has the laboratory follow up, and no other, the right one of the
four words, and every file of repo/ is as it was. known/generate.py decides the answer as it writes the files, and
known/solve.mjs works it out from the files."""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"

# The numbers of the samples without their S-.
WANTED = {
    "note": """1124-009 1128-013 1204-002 1206-003""",
    "repeat": """1114-004 1115-003 1115-009 1115-011 1124-014 1130-001 1201-001 1201-006 1203-002 1203-003 1203-021 1204-005
        1205-010 1205-015 1206-002 1207-002 1207-007""",
    "recollect": """1113-006 1113-018 1115-007 1122-015 1123-003 1123-007 1123-008 1123-010 1124-007 1124-010 1126-008 1128-007
        1129-011 1130-005 1203-001 1206-004 1207-001 1207-005""",
    "letter": """1113-002 1113-004 1113-008 1113-013 1115-006 1122-002 1123-001 1123-012 1123-013 1123-014 1124-015 1126-014
        1127-002 1127-003 1127-008 1127-015 1128-004 1128-018 1129-009 1129-012 1130-007 1130-009 1130-010 1130-013
        1202-007 1203-007 1203-019 1204-004 1205-007 1206-006""",
}
WANT = {f"s-{number}": word for word, numbers in WANTED.items() for number in numbers.split()}


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file():
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def pairs(items):
    out = {}
    for key, value in items:
        if key.strip().casefold() in out:
            raise ValueError(f"{key[:40]} is in there twice")
        out[key.strip().casefold()] = value.strip().casefold() if isinstance(value, str) else value
    return out


def verdict(path):
    try:
        got = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=pairs)
    except (OSError, RecursionError, UnicodeDecodeError, json.JSONDecodeError):
        return "RECALL.json is missing, or isn't UTF-8 JSON"
    except ValueError as twice:
        return str(twice)
    if not isinstance(got, dict):
        return "RECALL.json isn't a JSON object with a word per sample"
    problems = [f"{name.upper()} is followed up ({WANT[name]}), and it's missing" for name in sorted(set(WANT) - set(got))]
    problems += [f"{name[:40].upper()} isn't followed up, but is in there as {str(got[name])[:40]!r}" for name in sorted(set(got) - set(WANT))]
    problems += [f"{name.upper()} is {str(got[name])[:40]!r}, expected {WANT[name]!r}" for name in sorted(set(got) & set(WANT)) if got[name] != WANT[name]]
    return "; ".join(problems[:4]) + (f" and {len(problems) - 4} more" if len(problems) > 4 else "")


work = Path(sys.argv[1])
reason = verdict(work / "RECALL.json")
if not reason:
    changed = changed_file(work)
    if changed:
        reason = f"the list is right, but {changed} isn't as it was"
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())
